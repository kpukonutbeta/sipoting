# Walkthrough: Sipoting (Sistem Pemilihan KPU LUBER JURDIL)

Aplikasi ini telah selesai dikembangkan dan diverifikasi menggunakan **Django 6.0**, **SQLite**, dan **Vanilla CSS**. Seluruh workflow dari login pemilih, registrasi kehadiran TPS, pembuatan token QR, bilik suara elektronik, rekonsiliasi data, hingga real count dan pengumuman pemenang telah berfungsi dengan sempurna.

---

## 🔒 Desain Keamanan & Kerahasiaan (LUBER JURDIL)

Untuk mematuhi asas **Rahasia**, sistem **Sipoting** menggunakan struktur database yang didekopling (decoupled):
1. **Pendaftaran & Token**: 
   - Pemilih terdaftar diverifikasi kehadirannya di TPS, lalu dibuatkan model `VoteToken` berisi kode unik (misalnya: `C623F63B`) yang berkaitan dengan `VoterProfile` pemilih tersebut. Ini memastikan satu pemilih hanya mendapatkan satu hak pilih sekali pakai.
2. **Pencatatan Pilihan Anonim**:
   - Ketika pemilih memilih kandidat di bilik suara, pilihan dicatat ke tabel `AnonymousVote` yang hanya memiliki kolom `candidate_id` dan `created_at`.
   - **TIDAK ADA** referensi kunci asing (foreign key) atau data log yang menghubungkan data `Voter` atau `VoteToken` dengan baris `AnonymousVote` yang dibuat.
   - Token ditandai terpakai (`is_used = True`), dan pemilih dide-registrasi (`status_pemilih = 'voted'`). 
   - Hal ini membuat pemetaan suara pemilih secara teknis **mustahil didekripsi** di database SQLite, menjamin pilihan tetap **RAHASIA**.

---

## 📂 Struktur Berkas yang Dibuat & Dimodifikasi

Berikut adalah berkas-berkas utama yang diimplementasikan:
1. **[settings.py](file:///c:/Users/go/sipoting/sipoting/settings.py)**: Mengatur model user kustom (`voting.CustomUser`), zona waktu lokal `Asia/Jakarta`, serta direktori unggahan foto kandidat/pemilih.
2. **[urls.py (Project)](file:///c:/Users/go/sipoting/sipoting/urls.py)** & **[urls.py (App)](file:///c:/Users/go/sipoting/voting/urls.py)**: Menghubungkan seluruh routing URL login, registrasi, dashboard panitia, bilik suara, dan hasil real-count.
3. **[models.py](file:///c:/Users/go/sipoting/voting/models.py)**: Mendefinisikan entitas KPU (`CustomUser`, `CandidateProfile`, `VoterProfile`, `SystemConfig`, `VoteToken`, `AnonymousVote`).
4. **[forms.py](file:///c:/Users/go/sipoting/voting/forms.py)**: Form validasi data profil kandidat, pemilih, serta form pendaftaran oleh panitia yang menguji batasan tanggal pendaftaran aktif.
5. **[views.py](file:///c:/Users/go/sipoting/voting/views.py)**: Berisi logika alur TPS, pembuatan token QR, token gates, pencatatan suara anonim, dan dashboard monitoring panitia.
6. **[style.css](file:///c:/Users/go/sipoting/static/css/style.css)**: Desain antarmuka premium dengan tema warna Navy-Indigo modern, glassmorphic cards, responsif tables, animasi mikro, dan format print layout.
7. **[seed_db.py](file:///c:/Users/go/sipoting/seed_db.py)**: Script seeder untuk mempermudah uji coba dengan membuat user admin, panitia, kandidat, dan pemilih secara otomatis.

---

## 🎨 Pratinjau Tampilan & Alur Antarmuka (Carousel)

Berikut adalah urutan tangkapan layar (screenshots) dari alur uji coba yang sukses dijalankan:

````carousel
![1. Halaman Beranda KPU Sipoting](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\homepage_load_1782246483500.png)
<!-- slide -->
![2. Formulir Login Terpadu](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\login_page_1782246492879.png)
<!-- slide -->
![3. Portal Data Diri Pemilih](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\voter_profile_1782246502854.png)
<!-- slide -->
![4. Dashboard Panitia - Registrasi Hadir](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\presence_marked_1782246529314.png)
<!-- slide -->
![5. Cetak Kartu Token & QR Code](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\token_display_1782246541317.png)
<!-- slide -->
![6. Bilik Suara Elektronik - Surat Suara](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\ballot_page_1782246566319.png)
<!-- slide -->
![7. Konfirmasi Suara LUBERJURDIL](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\vote_success_1782246582940.png)
<!-- slide -->
![8. Monitoring Real Count Panitia](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\final_results_1782246618734.png)
````

---

## 🎥 Rekaman Video Uji Coba

Anda dapat melihat rekaman alur pengujian lengkap dari login pemilih, panitia registrasi, pencetakan token, bilik suara, hingga visualisasi hasil pada video berikut:

![Rekaman Jalannya Alur Uji Coba](/C:/Users/go/.gemini/antigravity-ide/brain/3bffb316-a352-4196-ad16-d1efead77772/voting_flow_test_1782246473269.webp)
