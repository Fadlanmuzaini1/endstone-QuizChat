#### (Choose your language below / Pilih bahasa dibawah)
[![English](https://img.shields.io/badge/Language-English-blue)](README-en.md)
[![Bahasa Indonesia](https://img.shields.io/badge/Language-Indonesia-green)](README.md)
---

# QuizChat (Endstone)
QuizChat is an Endstone plugin for Minecraft Bedrock that automatically triggers in-chat quizzes with rewards. Questions are pulled from `questions.txt` and appear at intervals defined in the configuration.

Players submit answers by typing them into the chat—either by selecting an option (A–D) or by typing the answer text itself. An incorrect answer prevents a player from submitting further guesses for that specific question, and standard chat messages are not counted as answers.

Questions are categorized into four difficulty levels (easy, medium, hard, and ultrahard), each with its own unique rewards. Intervals, response time limits, category probability, rewards, and message text can all be customized via `config.toml`.

In-chat quizzes with rewards for Minecraft Bedrock (Endstone). Questions appear automatically; players respond by typing in the chat. An incorrect answer means the player cannot guess again for that question.

## Installation
1. Place the `.whl` file into the `plugins/` folder of your Endstone server, then restart the server.
2. The `config.toml` and `questions.txt` files will be automatically generated in `plugins/quizchat/`.

## Commands (OP)
- `/quiz start [easy|medium|hard|ultrahard]` - Trigger a question immediately
- `/quiz stop` - Stop an ongoing quiz
- `/quiz reload` - Reload the configuration and the question bank
- `/quiz status` - View current settings and the total number of questions
