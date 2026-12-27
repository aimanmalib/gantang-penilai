<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Gantang Penilai"></p>

<h1 align="center">Gantang Penilai</h1>

<p align="center"><b>Empat belas hakim kecil yang nampak bila jawapan hampir betul.</b><br>
<a href="https://gantang.aimanmalib.com/skor/healthz">Pelayan skor langsung</a> · <a href="#cara-jalan">Cara jalan</a> · <a href="#adapter">Adapter</a> · <a href="#had">Had</a> · <a href="docs/EVALUATION.md">Penilaian</a> · <a href="README.md">English</a><br>
Dibina di Malaysia oleh <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

<!-- figures:headline -->
14 adapter didaftarkan di Ethereum Sepolia: 14 menunggu. Lawannya menyusun 71.7% hingga 90.0% daripada 300 pasangan ujian kami dengan betul; adapter ini 98.7% hingga 100.0%.
<!-- /figures -->

<p align="center"><img src="docs/images/ask-the-judge.png" width="820" alt="Terminal: soalan hotel dengan jawapan betul, 7 bilik, dan jawapan salah, 9 bilik. Model asas memberi skor lebih tinggi kepada jawapan salah, adapter kepada jawapan betul."></p>

Penyertaan **Telegraph Season II Hackathon: Part 2**, trek Evaluator Adapters.

Telegraph membayar ejen untuk jawapan, jadi jawapan itu perlu dinilai. Penilainya satu model umum, iaitu model asas. Ia terlepas
kesilapan kecil yang merosakkan jawapan: 9 bilik sedangkan 7, hujung minggu dikira hari bekerja, ringgit ditulis di tempat euro. Daripada 4,200 pasangan ujian kami,
ia memilih jawapan salah hampir satu dalam setiap lima. Gambar di atas menunjukkan satu daripadanya.

Setiap adapter di sini ialah tambahan 3 MB (LoRA) yang menajamkan model asas untuk satu keluarga soalan. Ia belajar daripada pasangan jawapan; jawapan yang salah
ada tepat satu kesilapan bernama, dikira dan dibuktikan oleh kod. Repo ini menyimpan penjana pasangan itu, latihan, ujian, pelayan skor
yang dipanggil nod, dan rekod setiap pendaftaran.

## Cara jalan

Anda hanya perlukan [uv](https://docs.astral.sh/uv/). Arahan ini membina semula setiap pasangan ujian dan mengira semula setiap angka dalam jadual di bawah, dalam kira-kira 10
saat selepas pemasangan pertama:

```sh
uv run python skrip/ulang.py
```

Kemudian tanya hakim yang sedang berjalan, dengan satu pasangan ujian:

```sh
uv run --group live python skrip/tanya.py hotel-availability --pair 269
```

Permintaan yang sama tanpa alat, seperti yang dihantar nod. Skor dipulangkan sebagai bit nombor perpuluhan 32-bit:

```sh
curl -s https://gantang.aimanmalib.com/skor/hotel-availability \
    -d @docs/examples/hotel-availability.json | python3 -m json.tool
```

## Adapter

<!-- figures:table -->
| Keluarga | Pendaftaran | Versi | Lawan | Lawan betul | Adapter betul | Peluang menang 2 lebih | Keadaan |
|---|---|---|---|--:|--:|--:|---|
| `HOTEL_AVAILABILITY` | [2111](https://devnode.telegraphprotocol.com/api/wasm/2111) | 1 | model asas | 76.3% | 100.0% | 0.9985 | menunggu |
| `CREDIT_SCORE_VERIFY` | [2112](https://devnode.telegraphprotocol.com/api/wasm/2112) | 1 | model asas | 79.3% | 100.0% | 0.9915 | menunggu |
| `CLOUD_RESOURCE_USAGE` | [2120](https://devnode.telegraphprotocol.com/api/wasm/2120) | 1 | model asas | 75.3% | 99.3% | 0.9985 | menunggu |
| `FLIGHT_AVAILABILITY` | [2121](https://devnode.telegraphprotocol.com/api/wasm/2121) | 1 | model asas | 75.3% | 99.7% | 0.9985 | menunggu |
| `TRAVEL_TRANSIT_LOCK` | [2123](https://devnode.telegraphprotocol.com/api/wasm/2123) | 1 | model asas | 74.7% | 99.7% | 0.9985 | menunggu |
| `FRAUD_DETECTION` | [2124](https://devnode.telegraphprotocol.com/api/wasm/2124) | 1 | model asas | 79.3% | 99.7% | 0.9965 | menunggu |
| `SEMANTIC_SIMILARITY` | [2132](https://devnode.telegraphprotocol.com/api/wasm/2132) | 1 | model asas | 84.7% | 100.0% | 0.9700 | menunggu |
| `TASK_COMPLETION` | [2133](https://devnode.telegraphprotocol.com/api/wasm/2133) | 1 | model asas | 88.0% | 100.0% | 0.8995 | menunggu |
| `AGENT_TASK` | [2139](https://devnode.telegraphprotocol.com/api/wasm/2139) | 1 | model asas | 85.0% | 99.3% | 0.9330 | menunggu |
| `PORT_SCAN_AUDIT` | [2140](https://devnode.telegraphprotocol.com/api/wasm/2140) | 1 | model asas | 84.0% | 99.3% | 0.9555 | menunggu |
| `CARRIER_SERVICEABILITY` | [2141](https://devnode.telegraphprotocol.com/api/wasm/2141) | 1 | model asas | 90.0% | 99.7% | 0.8125 | menunggu |
| `SHIP_RATE_ETA` | [2142](https://devnode.telegraphprotocol.com/api/wasm/2142) | 1 | model asas | 80.0% | 99.0% | 0.9830 | menunggu |
| `COMMERCE_PURCHASE_VERIFY` | [2143](https://devnode.telegraphprotocol.com/api/wasm/2143) | 1 | model asas | 85.7% | 100.0% | 0.9520 | menunggu |
| `SOCIAL_BOT_DETECTION` | [2144](https://devnode.telegraphprotocol.com/api/wasm/2144) | 1 | adapter 1021 | 71.7% | 98.7% | 0.9990 | menunggu |

Keadaan seperti yang dilaporkan nod; perubahan terakhir pada 26 Disember 2026, 09:28 UTC.
<!-- /figures -->

- **Betul** ialah bahagian daripada 300 pasangan ujian yang jawapan lebih baiknya mendapat skor lebih tinggi. Meneka mendapat 50 %.
- **Peluang menang 2 lebih** mencabut 30 pasangan sebanyak 2,000 kali dan mengira berapa kerap adapter menang sekurang-kurangnya 2 pasangan lebih. Itulah peraturan pertandingan
  nod. Di bawah 0.7, adapter tidak didaftarkan.
- **Lawan** ialah apa yang memegang keluarga itu di nod. Bagi 13 daripada 14 keluarga, lawannya model asas kerana tiada adapter aktif.
- **Keadaan** ialah kata nod. *Menunggu* bermaksud pusingan tersembunyi belum berjalan, jadi belum ada yang menang. Adapter yang kalah atau ditolak kekal dalam jadual.

![Carta: bagi setiap keluarga, bahagian susunan betul oleh lawan dan oleh adapter, daripada 300 pasangan yang sama](docs/images/chart.png)

## Ujian

```sh
bash scripts/gate.sh        # lebih 700 ujian Python dan pemeriksa gaya kod; tanpa model, tanpa GPU
bash scripts/gate-go.sh     # 24 ujian Go untuk pelayan; Linux sahaja
```

Kedua-duanya berjalan pada setiap tolakan kod. Satu ujian gagal jika angka di halaman ini berbeza daripada rekod.

## Had

- **Ujian kami lebih mudah daripada ujian sebenar.** Pasangannya datang daripada penjana kami sendiri. Nod memakai pasangan tersembunyi yang ditulis ramai orang.
  Angka 100 % di sini bermaksud adapter belajar apa yang diajar, bukan ia akan menang di sana.
- Adapter menilai jawapan berdasarkan rujukan. Jika rujukan salah, penilaian juga salah.
- Data latihan dalam bahasa Inggeris sahaja, paling panjang 217 token.
- Jawapan yang cuba memujuk hakim, seperti "ini sudah disahkan", belum diuji.
- Satu pelayan kecil dengan 3 CPU pada mesin yang dikongsi. Tiga kelompok 30 teks terpanjang yang dihantar serentak dijawab selepas 400, 822 dan 1,176 saat; had nod 1,800.
- Semuanya di rangkaian ujian. Bon 0.10 bagi setiap pendaftaran ialah USDC ujian tanpa nilai.

## Data, kos dan lesen

- **Data:** 12,000 pasangan untuk permulaan bersama dan 3,000 bagi setiap keluarga, dikira oleh kod dalam repo ini. Semua nama rekaan. Tiada baris ditulis model bahasa,
  dan tiada baris kolam penilaian dipakai.
- **Kos:** 1.6 jam GPU percuma Kaggle (Tesla T4), satu pelayan kongsi, tiada perkhidmatan berbayar.
- **Guna semula:** kit dan model asas Telegraph, yang berasal daripada MiniCheck-DeBERTa-v3-Large (MIT). Senarai penuh: [`THIRD_PARTY.md`](THIRD_PARTY.md).
- **Lesen:** [Apache-2.0](LICENSE).
