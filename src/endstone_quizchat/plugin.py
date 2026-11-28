import shutil
from pathlib import Path
from typing import Dict, Optional

from endstone import Player
from endstone.command import Command, CommandSender
from endstone.event import PlayerChatEvent, event_handler
from endstone.plugin import Plugin

from endstone_quizchat.quiz import (
    DIFFICULTIES,
    LETTERS,
    ActiveQuiz,
    QuestionPicker,
    build_options,
    load_questions,
    normalize_difficulty,
)

TICKS_PER_SECOND = 20

DEFAULT_REWARDS = {
    "easy": {"name": "EASY", "color": "&a", "text": "5x Iron Ingot",
             "commands": ['give "{player}" iron_ingot 5']},
    "medium": {"name": "MEDIUM", "color": "&e", "text": "5x Gold Ingot",
               "commands": ['give "{player}" gold_ingot 5']},
    "hard": {"name": "HARD", "color": "&c", "text": "3x Diamond",
             "commands": ['give "{player}" diamond 3']},
    "ultrahard": {"name": "ULTRA HARD", "color": "&5", "text": "1x Netherite Ingot",
                  "commands": ['give "{player}" netherite_ingot 1']},
}

DEFAULT_MESSAGES = {
    "question_header": "{prefix}{color}&l{category} &r&7| Hadiah: &e{reward}",
    "question_body": "&f{question}",
    "question_footer": "&7Ketik jawabanmu di chat! &cSalah = tidak bisa menjawab lagi. &7(Waktu: {seconds} detik)",
    "option_line": "&b{letter}. &f{option}",
    "correct_broadcast": "{prefix}&a{player} &fmenjawab benar! Jawaban: &e{answer} &7| Hadiah: &e{reward}",
    "wrong_private": "{prefix}&cJawabanmu salah! Kamu tidak bisa menjawab lagi di pertanyaan ini.",
    "timeout_no_winner": "{prefix}&cWaktu habis! Tidak ada yang menjawab benar. Jawaban: &e{answer}",
    "all_failed": "{prefix}&cSemua pemain sudah salah menjawab. Jawaban: &e{answer}",
    "timeout_with_winners": "{prefix}&fKuis selesai! Pemenang: &a{winners}",
    "stopped": "{prefix}&7Kuis dihentikan oleh admin. Jawaban: &e{answer}",
}


def _color(text: str) -> str:
    return str(text).replace("&", "\u00a7")


def _fill(template: str, **values: str) -> str:
    """Isi placeholder {nama} tanpa str.format (aman untuk teks yang mengandung kurung kurawal)."""
    out = _color(template)
    for key, val in values.items():
        out = out.replace("{" + key + "}", str(val))
    return out


class QuizChatPlugin(Plugin):
    api_version = "0.10"
    description = "Kuis berhadiah di chat dengan 4 tingkat kesulitan."
    authors = ["QuizChat"]

    commands = {
        "quiz": {
            "description": "Kelola kuis chat (start/stop/reload/status)",
            "usages": [
                "/quiz",
                "/quiz <action: str>",
                "/quiz <action: str> <difficulty: str>",
            ],
            "aliases": ["kuis"],
            "permissions": ["quizchat.command.quiz"],
        }
    }

    permissions = {
        "quizchat.command.quiz": {
            "description": "Mengelola kuis chat",
            "default": "op",
        }
    }

    # ------------------------------------------------------------------ lifecycle
    def on_enable(self) -> None:
        self.save_default_config()
        self._copy_default_questions()
        self.register_events(self)

        self._active: Optional[ActiveQuiz] = None
        self._ask_task = None
        self._picker = QuestionPicker({d: [] for d in DIFFICULTIES})

        self._load_all()
        self._schedule()
        self.logger.info("QuizChat aktif.")

    def on_disable(self) -> None:
        try:
            self.server.scheduler.cancel_tasks(self)
        except Exception:
            pass
        self._active = None

    # ------------------------------------------------------------------ config & data
    def _cfg(self, key: str, default):
        return self.config.get(key, default)

    def _msg(self, key: str, **values: str) -> str:
        messages = self.config.get("messages", {}) or {}
        template = messages.get(key, DEFAULT_MESSAGES[key])
        values.setdefault("prefix", self._cfg("prefix", "&l&6[Kuis]&r "))
        return _fill(template, **values)

    def _reward(self, difficulty: str) -> dict:
        rewards = self.config.get("rewards", {}) or {}
        base = dict(DEFAULT_REWARDS[difficulty])
        base.update(rewards.get(difficulty, {}) or {})
        return base

    def _questions_path(self) -> Path:
        return Path(self.data_folder) / str(self._cfg("questions_file", "questions.txt"))

    def _copy_default_questions(self) -> None:
        """Salin bank soal bawaan ke folder data bila belum ada."""
        target = self._questions_path()
        if target.exists():
            return
        source = Path(__file__).parent / "questions.txt"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        except OSError as e:
            self.logger.error(f"Gagal menyalin questions.txt bawaan: {e}")

    def _load_all(self) -> None:
        path = self._questions_path()
        try:
            pool, warnings = load_questions(path)
        except OSError as e:
            self.logger.error(f"Tidak bisa membaca {path}: {e}")
            pool, warnings = {d: [] for d in DIFFICULTIES}, []
        for w in warnings[:10]:
            self.logger.warning(f"{path.name} {w}")
        if len(warnings) > 10:
            self.logger.warning(f"... dan {len(warnings) - 10} peringatan lain.")
        self._picker = QuestionPicker(pool)
        total = sum(len(v) for v in pool.values())
        detail = ", ".join(f"{d}={len(pool[d])}" for d in DIFFICULTIES)
        self.logger.info(f"Memuat {total} pertanyaan ({detail}).")

    def _schedule(self) -> None:
        if self._ask_task is not None:
            try:
                self._ask_task.cancel()
            except Exception:
                pass
        try:
            minutes = float(self._cfg("interval_minutes", 10))
        except (TypeError, ValueError):
            minutes = 10.0
        ticks = max(TICKS_PER_SECOND, int(minutes * 60 * TICKS_PER_SECOND))
        self._ask_task = self.server.scheduler.run_task(
            self, self._scheduled_ask, delay=ticks, period=ticks
        )

    # ------------------------------------------------------------------ asking
    def _scheduled_ask(self) -> None:
        if self._active is not None:
            return
        if len(self.server.online_players) < int(self._cfg("min_players", 1)):
            return
        self._ask()

    def _ask(self, difficulty: Optional[str] = None) -> bool:
        if difficulty is None:
            weights = self.config.get("difficulty_weights", {}) or {}
            difficulty = self._picker.pick_difficulty(weights)
        if difficulty is None:
            self.logger.warning("Tidak ada pertanyaan yang bisa ditampilkan (cek bank soal / bobot).")
            return False
        question = self._picker.pick(difficulty)
        if question is None:
            return False

        show_options = bool(self._cfg("show_options", True))
        quiz = ActiveQuiz(question, build_options(question), show_options)
        self._active = quiz

        reward = self._reward(difficulty)
        seconds = max(5, int(self._cfg("answer_time_seconds", 30)))
        lines = [
            self._msg("question_header", color=_color(reward["color"]),
                      category=reward["name"], reward=reward["text"]),
            self._msg("question_body", question=question.text),
        ]
        if show_options:
            for letter, option in zip(LETTERS, quiz.options):
                lines.append(self._msg("option_line", letter=letter, option=option))
        lines.append(self._msg("question_footer", seconds=seconds))
        self.server.broadcast_message("\n".join(lines))

        quiz.timeout_task = self.server.scheduler.run_task(
            self, self._on_timeout, delay=seconds * TICKS_PER_SECOND
        )
        return True

    def _finish(self) -> Optional[ActiveQuiz]:
        quiz, self._active = self._active, None
        if quiz is not None and quiz.timeout_task is not None:
            try:
                quiz.timeout_task.cancel()
            except Exception:
                pass
        return quiz

    def _on_timeout(self) -> None:
        quiz = self._active
        if quiz is None:
            return
        self._active = None
        if quiz.winners:
            self.server.broadcast_message(
                self._msg("timeout_with_winners", winners=", ".join(quiz.winners.values()))
            )
        else:
            self.server.broadcast_message(
                self._msg("timeout_no_winner", answer=quiz.question.answer)
            )

    # ------------------------------------------------------------------ answering
    @event_handler
    def on_player_chat(self, event: PlayerChatEvent) -> None:
        quiz = self._active
        if quiz is None:
            return
        player: Player = event.player
        uid = str(player.unique_id)
        if uid in quiz.failed or uid in quiz.winners:
            return  # sudah menjawab: chat biasa

        message = event.message
        prefix = str(self._cfg("answer_prefix", ""))
        if prefix:
            if not message.startswith(prefix):
                return
            message = message[len(prefix):]

        result = quiz.check(message)
        if result is None:
            return  # pesan kosong / hanya simbol: bukan jawaban

        if self._cfg("hide_answers_in_chat", True):
            event.cancel()

        if result:
            self._on_correct(quiz, player, uid)
        else:
            quiz.failed.add(uid)
            player.send_message(self._msg("wrong_private"))
            self._check_everyone_failed(quiz)

    def _on_correct(self, quiz: ActiveQuiz, player: Player, uid: str) -> None:
        quiz.winners[uid] = player.name
        reward = self._reward(quiz.question.difficulty)
        self._give_reward(player, reward, quiz.question.difficulty)
        self.server.broadcast_message(
            self._msg("correct_broadcast", player=player.name,
                      answer=quiz.question.answer, reward=reward["text"])
        )
        if self._cfg("only_first_winner", True):
            self._finish()

    def _give_reward(self, player: Player, reward: dict, difficulty: str) -> None:
        for template in reward.get("commands", []) or []:
            command = (
                str(template)
                .replace("{player}", player.name)
                .replace("{difficulty}", reward.get("name", difficulty))
                .lstrip("/")
            )
            try:
                ok = self.server.dispatch_command(self.server.command_sender, command)
                if not ok:
                    self.logger.warning(f"Perintah hadiah gagal dijalankan: {command}")
            except Exception as e:  # noqa: BLE001
                self.logger.error(f"Error menjalankan '{command}': {e}")
        self.logger.info(f"{player.name} menjawab benar ({difficulty}) -> {reward.get('text')}")

    def _check_everyone_failed(self, quiz: ActiveQuiz) -> None:
        """Tutup lebih awal bila semua pemain online sudah salah dan belum ada pemenang."""
        if quiz.winners:
            return
        online = {str(p.unique_id) for p in self.server.online_players}
        if online and online.issubset(quiz.failed):
            self._finish()
            self.server.broadcast_message(self._msg("all_failed", answer=quiz.question.answer))

    # ------------------------------------------------------------------ command
    def on_command(self, sender: CommandSender, command: Command, args: list[str]) -> bool:
        action = args[0].lower() if args else "help"

        if action == "start":
            if self._active is not None:
                sender.send_error_message("Masih ada kuis yang berjalan.")
                return True
            difficulty = None
            if len(args) > 1:
                difficulty = normalize_difficulty(args[1])
                if difficulty is None:
                    sender.send_error_message("Tingkat harus: easy, medium, hard, atau ultrahard.")
                    return True
            if not self._ask(difficulty):
                sender.send_error_message("Tidak ada pertanyaan untuk tingkat tersebut.")
            return True

        if action == "stop":
            quiz = self._finish()
            if quiz is None:
                sender.send_error_message("Tidak ada kuis yang berjalan.")
            else:
                self.server.broadcast_message(self._msg("stopped", answer=quiz.question.answer))
            return True

        if action == "reload":
            self.reload_config()
            self._finish()
            self._load_all()
            self._schedule()
            sender.send_message("Konfigurasi dan bank pertanyaan dimuat ulang.")
            return True

        if action == "status":
            pool = self._picker.pool
            counts = ", ".join(f"{d}={len(pool[d])}" for d in DIFFICULTIES)
            sender.send_message(
                f"Interval: {self._cfg('interval_minutes', 10)} menit | "
                f"Waktu jawab: {self._cfg('answer_time_seconds', 30)} dtk"
            )
            sender.send_message(f"Pertanyaan: {counts}")
            if self._active:
                sender.send_message(f"Kuis aktif ({self._active.question.difficulty}): "
                                    f"{self._active.question.text}")
            else:
                sender.send_message("Tidak ada kuis aktif.")
            return True

        sender.send_message("Pemakaian: /quiz <start [easy|medium|hard|ultrahard] | stop | reload | status>")
        return True
