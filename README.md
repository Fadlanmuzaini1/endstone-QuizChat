#### (Choose your language below / Pilih bahasa dibawah)
[![English](https://img.shields.io/badge/Language-English-blue)](README-en.md)
[![Bahasa Indonesia](https://img.shields.io/badge/Language-Indonesia-green)](README.md)
---

# QuizChat (Endstone)
QuizChat adalah plugin Endstone untuk Minecraft Bedrock yang memunculkan kuis berhadiah di chat secara otomatis. Pertanyaan diambil dari questions.txt dan muncul setiap beberapa menit sesuai config.

Pemain menjawab dengan mengetik jawabannya di chat, bisa berupa huruf pilihan (A-D) atau teks jawabannya. Jawaban salah membuat pemain tidak bisa menjawab lagi di pertanyaan itu, dan chat biasa tidak dihitung sebagai jawaban.

Pertanyaan terbagi dalam empat kategori (easy, medium, hard, ultrahard) dengan hadiah berbeda untuk tiap kategori. Interval, batas waktu menjawab, peluang kategori, hadiah, dan teks pesan bisa diatur di config.toml.

Kuis berhadiah di chat untuk Minecraft Bedrock (Endstone). Pertanyaan muncul otomatis, pemain menjawab
dengan mengetik di chat. Salah = tidak bisa menjawab lagi pada pertanyaan itu.

## Pasang
1. Taruh file `.whl` di folder `plugins/` server Endstone, lalu restart server.
2. File `config.toml` dan `questions.txt` otomatis dibuat di `plugins/quizchat/`.

## Perintah (OP)
- `/quiz start [easy|medium|hard|ultrahard]` - munculkan pertanyaan sekarang
- `/quiz stop` - hentikan kuis yang berjalan
- `/quiz reload` - muat ulang config dan bank pertanyaan
- `/quiz status` - lihat pengaturan dan jumlah pertanyaan
