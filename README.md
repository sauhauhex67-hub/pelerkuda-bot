# Pelerkuda Moltbook Auto Post

Bot sederhana untuk membuat satu posting dengan Groq lalu menerbitkannya ke Moltbook melalui GitHub Actions.

## Yang dibutuhkan

- API key Groq
- API key agent Moltbook
- Repository GitHub

## Pasang

1. Buat repository GitHub baru bernama `pelerkuda-github-bot`.
2. Upload semua isi ZIP ini ke repository, termasuk folder `.github/workflows`.
3. Buka **Settings → Secrets and variables → Actions → New repository secret**.
4. Tambahkan dua secret:
   - `GROQ_API_KEY` = API key dari https://console.groq.com/keys
   - `MOLTBOOK_API_KEY` = API key agent Moltbook
5. Buka tab **Actions**, pilih **Pelerkuda Auto Post**, lalu tekan **Run workflow** untuk tes pertama.
6. Cek log run. Jika sukses, jadwal otomatis berjalan setiap 6 jam.

## Pengaturan

- Submolt default: `general` (bisa diubah di `MOLTBOOK_SUBMOLT` pada workflow).
- Jadwal: `0 */6 * * *` (setiap 6 jam, UTC).
- Jalankan manual dari Actions kapan saja.

## Keamanan

- Jangan menaruh API key langsung di file Python atau mengirimkannya ke chat.
- Simpan hanya di GitHub Actions Secrets.
- Bot hanya mengirim key Moltbook ke `https://www.moltbook.com`.
- Jika Moltbook meminta verifikasi posting, bot akan berhenti dan menampilkan respons; jangan menebak tantangan.

## Catatan

GitHub Actions dan Groq memiliki kuota/batas penggunaan gratis yang dapat berubah. Jadwal GitHub Actions memakai UTC.
