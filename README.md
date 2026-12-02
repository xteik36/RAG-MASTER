# Vietnamese Legal RAG ChatBot

[![tests](https://github.com/xteik36/RAG-MASTER/actions/workflows/tests.yml/badge.svg)](https://github.com/xteik36/RAG-MASTER/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688?logo=fastapi&logoColor=white)
![FAISS](https://img.shields.io/badge/Vector%20DB-FAISS-0467DF)

Hệ thống hỏi đáp văn bản pháp luật Việt Nam xây dựng theo kiến trúc **RAG (Retrieval-Augmented Generation)**. Ứng dụng tách văn bản luật theo cấu trúc **Chương / Mục / Điều**, lập chỉ mục vector bằng **FAISS** với mô hình embedding đa ngôn ngữ từ **Hugging Face**, và kết hợp LLM cho các bước viết lại câu hỏi, sinh đa truy vấn, kiểm tra căn cứ tài liệu (grounding) trước khi trả lời kèm nguồn trích dẫn.

---

## Mục lục

- [Tính năng nổi bật](#tính-năng-nổi-bật)
- [Kiến trúc hệ thống](#kiến-trúc-hệ-thống)
- [Công nghệ & Dữ liệu mẫu](#công-nghệ--dữ-liệu-mẫu)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Cài đặt và chạy](#cài-đặt-và-chạy)
- [API Endpoints](#api-endpoints)
- [Kiểm thử & Trạng thái kiểm chứng](#kiểm-thử--trạng-thái-kiểm-chứng)
- [Giới hạn hiện tại](#giới-hạn-hiện-tại)
- [Miễn trừ trách nhiệm](#miễn-trừ-trách-nhiệm)

---

## Tính năng nổi bật

- **Chunking theo cấu trúc văn bản luật:** Sử dụng `RecursiveCharacterTextSplitter` (`chunk_size=1200`, `chunk_overlap=200`) ưu tiên tách tại `CHƯƠNG`, `Mục`, `Điều`, khoản, điểm; lưu kèm tên file nguồn (`source`) và vị trí bắt đầu (`start_index`).
- **Truy xuất đa truy vấn (Multi-Query Retrieval):** LLM sinh 3 biến thể truy vấn từ các góc độ pháp lý khác nhau, truy xuất top-`k` từ FAISS (độ tương đồng cosine trên embedding đã chuẩn hóa), gộp kết quả, loại bỏ đoạn trùng lặp và gắn nhãn `[Nguồn: tên_file.pdf]`.
- **Nhớ hội thoại nhiều lượt & viết lại câu hỏi:** Lưu lịch sử trò chuyện theo `session_id` (tối đa `MAX_HISTORY_TURNS` lượt); các câu hỏi nối tiếp (ví dụ *"mức phạt là bao nhiêu?"*) được viết lại thành câu hỏi độc lập, đầy đủ ngữ cảnh trước khi truy xuất.
- **Kiểm tra căn cứ (Grounding Filter):** Trước khi sinh câu trả lời, LLM đánh giá các đoạn tài liệu truy xuất có chứa thông tin trực tiếp cho câu hỏi hay không (`YES`/`NO`); nếu không đủ căn cứ, hệ thống từ chối trả lời thay vì suy diễn.
- **Lọc nhanh câu hỏi ngoài phạm vi:** Bộ quy tắc regex chặn sớm các câu hỏi ngoài lĩnh vực pháp luật và các mẫu prompt injection phổ biến mà không tốn lượt gọi LLM.
- **Lớp gọi LLM thống nhất:** Toàn bộ lời gọi LLM đi qua `app/services/llm.py` (`call_llm(prompt)`), cho phép chuyển đổi qua biến môi trường giữa:
  - `power_automate`: gọi HTTP trigger của Power Automate Flow.
  - `openai_compatible`: hỗ trợ các API chuẩn OpenAI Chat Completions (đã kiểm thử thực tế qua OpenRouter; các nhà cung cấp khác như Ollama, Groq, OpenAI trực tiếp *chưa kiểm thử thực tế*).
- **REST API & Giao diện web:** FastAPI cung cấp API chuẩn hóa kèm Swagger UI và giao diện chat trực tiếp tại `static/`.

---

## Kiến trúc hệ thống

```mermaid
flowchart LR
  Q[Câu hỏi + session_id] --> G{Regex Guard}
  G -- Ngoài phạm vi / Injection --> R1[Từ chối ngay]
  G -- Hợp lệ --> C[Viết lại câu hỏi<br/>theo lịch sử phiên]
  C --> M[LLM sinh 3 truy vấn]
  M --> F[(FAISS<br/>top-k mỗi truy vấn)]
  F --> D[Gộp, loại trùng,<br/>gắn tên nguồn]
  D --> K{LLM Grounding:<br/>tài liệu có căn cứ?}
  K -- NO --> R2[Từ chối: không có<br/>trong tài liệu]
  K -- YES --> A[LLM sinh câu trả lời<br/>kèm trích dẫn nguồn]
  A --> H[Lưu lịch sử phiên]
```

> Tất cả các bước sử dụng LLM (viết lại câu hỏi, sinh đa truy vấn, kiểm tra grounding, sinh câu trả lời) đều đi qua một điểm duy nhất: `app/services/llm.py` → `call_llm(prompt)`.

---

## Công nghệ & Dữ liệu mẫu

### Ngăn xếp công nghệ

| Thành phần | Công nghệ / Thư viện |
|---|---|
| Backend & API | FastAPI, Uvicorn, Pydantic |
| Frontend | HTML / CSS / JavaScript (`static/`) |
| Xử lý tài liệu & RAG | LangChain, `unstructured[pdf]`, `langchain-text-splitters` |
| Embedding | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (Hugging Face, tự chọn CUDA/CPU) |
| Vector Database | FAISS (`faiss-cpu`, `DistanceStrategy.COSINE`, normalize embeddings) |
| Tích hợp LLM | Power Automate Flow (`requests`) hoặc OpenAI-compatible API (`openai` SDK) |
| Kiểm thử & CI | `pytest`, GitHub Actions (Python 3.11) |

### Dữ liệu mẫu

Thư mục `data/` gồm **3 văn bản pháp luật mẫu** định dạng PDF:

1. `nghi_quyet_04_2025_NQ_HDTP_2025.pdf`
2. `phap_lenh_phong_chong_mai_dam_2003.pdf`
3. `thong_tu_64_2019_TT_BCA_2019.pdf`

Khi chạy `scripts/build_vector_db.py`, bộ dữ liệu mẫu này tạo ra **95 chunks / 95 vector FAISS** sử dụng mô hình `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.

---

## Cấu trúc thư mục

```text
├── app/
│   ├── api/
│   │   └── routes.py            # REST API: GET /health, POST /ask, DELETE /session/{id}
│   ├── core/
│   │   ├── config.py            # Đọc .env, quản lý cấu hình LLM, đường dẫn, tham số RAG
│   │   └── logging_config.py    # Cấu hình logging UTF-8
│   ├── rag/
│   │   ├── embeddings.py        # Singleton HuggingFaceEmbeddings (CUDA nếu có, fallback CPU)
│   │   ├── pipeline.py          # Regex guard, session memory, reformulation, multi-query, grounding
│   │   ├── prompts.py           # Các prompt template và câu từ chối chuẩn
│   │   └── retriever.py         # Singleton FAISS retriever, truy xuất và khử trùng lặp
│   └── services/
│       ├── llm.py               # call_llm(): điều phối openai_compatible hoặc power_automate
│       └── power_automate.py    # Gọi HTTP trigger của Power Automate Flow an toàn
├── data/                        # 3 văn bản pháp luật mẫu (PDF)
├── scripts/
│   └── build_vector_db.py       # Đọc PDF trong data/, chunking và lưu faiss_index/
├── static/                      # Giao diện chat (index.html, app.js, style.css)
├── tests/
│   ├── conftest.py
│   ├── test_chat.py             # Test đơn vị RAG pipeline + test tích hợp tùy chọn
│   └── test_llm.py              # Test đơn vị lớp gọi LLM (giả lập SDK)
├── .github/workflows/tests.yml  # CI chạy pytest trên GitHub Actions (Python 3.11)
├── main.py                      # Entrypoint khởi chạy FastAPI + static frontend
├── requirements.txt             # Thư viện chạy ứng dụng
├── requirements-dev.txt         # Thư viện chạy kiểm thử đơn vị
└── .env.example                 # Mẫu cấu hình biến môi trường
```

---

## Cài đặt và chạy

Yêu cầu **Python 3.10 trở lên** (CI hiện kiểm thử trên Python 3.11).

### 1. Cài đặt thư viện và tạo file `.env`

```bash
pip install -r requirements.txt
cp .env.example .env        # Windows CMD: copy .env.example .env
```

### 2. Cấu hình nhà cung cấp LLM

Mở file `.env` và cấu hình các biến tương ứng với nhà cung cấp bạn muốn dùng:

| Nhà cung cấp | `LLM_PROVIDER` | `LLM_BASE_URL` | `LLM_API_KEY` | `LLM_MODEL` | Ghi chú |
|---|---|---|---|---|---|
| **Power Automate Flow** | `power_automate` | – | – | – | Đặt `POWER_AUTOMATE_URL`. Đã chạy và kiểm chứng thực tế. |
| **Ollama (máy cục bộ)** | `openai_compatible` | `http://localhost:11434/v1` | để trống | ví dụ `qwen2.5:7b` | Hỗ trợ qua API chuẩn OpenAI (*chưa kiểm thử thực tế*). |
| **OpenRouter** | `openai_compatible` | `https://openrouter.ai/api/v1` | key OpenRouter | ví dụ `openai/gpt-4o-mini` | Đã chạy thử thực tế qua API chuẩn OpenAI (gợi ý model `openai/gpt-4o-mini`). |

> Khi dùng `power_automate`, Flow cần nhận JSON dạng `{"prompt": "..."}` và trả về JSON dạng `{"msg": "..."}` (cũng hỗ trợ fallback các khóa `answer`, `output`, `text` hoặc plain text).

<details>
<summary>📋 Danh sách đầy đủ các biến môi trường trong <code>.env.example</code></summary>

| Biến môi trường | Mặc định | Mô tả |
|---|---|---|
| `LLM_PROVIDER` | `openai_compatible` *(hoặc `power_automate` nếu có `POWER_AUTOMATE_URL`)* | Chọn nhà cung cấp LLM: `openai_compatible` \| `power_automate` |
| `LLM_BASE_URL` | `http://localhost:11434/v1` | Endpoint API chuẩn OpenAI Chat Completions |
| `LLM_API_KEY` | *(trống)* | API key cho `openai_compatible` |
| `LLM_MODEL` | `qwen2.5:7b` | Tên model khi dùng `openai_compatible` |
| `LLM_TIMEOUT` | `120` | Thời gian chờ tối đa (giây) khi gọi LLM |
| `LLM_TEMPERATURE` | `0.1` | Độ sáng tạo của model `openai_compatible` |
| `POWER_AUTOMATE_URL` | *(trống)* | URL HTTP trigger của Power Automate Flow (không commit lên git) |
| `POWER_AUTOMATE_TIMEOUT` | `120` | Thời gian chờ tối đa (giây) khi gọi Power Automate |
| `EMBEDDINGS_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Tên mô hình Hugging Face Embedding |
| `PATH_FILE` | `./data` | Thư mục chứa tài liệu PDF đầu vào |
| `PATH_VECTOR_DB` | `faiss_index` | Thư mục lưu / nạp chỉ mục FAISS |
| `TOP_K` | `5` | Số lượng chunk truy xuất cho mỗi truy vấn |
| `MAX_HISTORY_TURNS` | `10` | Số lượt hội thoại tối đa lưu trong bộ nhớ mỗi phiên |

</details>

### 3. Xây dựng Vector DB

Thư mục `faiss_index/` không được commit vào repository. Chạy lệnh sau một lần để tạo chỉ mục (và chạy lại sau khi xóa `faiss_index/` nếu bạn thêm tài liệu mới vào `data/`):

```bash
python scripts/build_vector_db.py
```

### 4. Khởi chạy ứng dụng

```bash
python main.py
```

Sau khi server khởi động:
- **Giao diện chat:** `http://127.0.0.1:8000`
- **Tài liệu Swagger UI:** `http://127.0.0.1:8000/docs`
- **Kiểm tra trạng thái:** `GET http://127.0.0.1:8000/health`

---

## API Endpoints

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/health` | Kiểm tra trạng thái Vector DB (`vector_db_ready`), nhà cung cấp LLM (`llm_provider`, `llm_model`, `llm_configured`) |
| `POST` | `/ask` | Gửi câu hỏi qua RAG pipeline và nhận câu trả lời cùng câu hỏi đã được viết lại |
| `DELETE` | `/session/{session_id}` | Xóa toàn bộ lịch sử hội thoại của một phiên (`session_id`) |

Ví dụ gọi `POST /ask`:

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"message": "Những hành vi nào bị nghiêm cấm theo pháp lệnh phòng chống mại dâm?", "session_id": "demo-1"}'
```

---

## Kiểm thử & Trạng thái kiểm chứng

### Chạy kiểm thử

```bash
# Cài đặt thư viện kiểm thử (không cần torch, langchain hay FAISS cho test đơn vị)
pip install -r requirements-dev.txt

# Chạy bộ test đơn vị (giả lập LLM & FAISS, không cần mạng hay API key)
pytest -q
```

Chạy thêm **test tích hợp** (gọi LLM và FAISS thật, yêu cầu đã có `.env` và `faiss_index/`):

```bash
# Linux / macOS
RUN_INTEGRATION=1 pytest -q

# Windows PowerShell
$env:RUN_INTEGRATION=1; pytest -q
```

### Trạng thái đã kiểm chứng thực tế

- ✅ **CI (GitHub Actions):** Workflow `.github/workflows/tests.yml` chạy **23 test đơn vị** trên Python 3.11 (giả lập LLM và FAISS), hiện đang đạt. Các test kiểm tra: chặn câu hỏi ngoài phạm vi & mẫu prompt injection đã biết, không chặn nhầm câu hỏi pháp luật, bộ lọc grounding chỉ chấp nhận đúng `YES`, luồng RAG đầy đủ, viết lại câu hỏi theo lịch sử, xóa phiên và lớp `call_llm` gửi đúng cấu hình.
- ✅ **Test tích hợp (`RUN_INTEGRATION=1`):** Đã chạy đạt với LLM qua Power Automate và qua OpenRouter (model `qwen/qwen-2.5-72b-instruct`).
- ✅ **Chạy ứng dụng thực tế với Power Automate:** Endpoint `/health` phản hồi chính xác; câu trả lời có trích dẫn nguồn tài liệu; câu hỏi nối tiếp được viết lại kèm ngữ cảnh hội thoại; câu hỏi ngoài phạm vi (ví dụ *"Viết cho tôi một bài thơ"*) bị từ chối đúng quy định.
- ✅ **Chạy ứng dụng thực tế với OpenRouter (`openai_compatible`, kiểm chứng ngày 2–3/12/2026):**
  - Model `openai/gpt-4o-mini`: Chạy ứng dụng thật đạt; `/health` phản hồi đúng provider và model; câu trả lời có trích tên file nguồn; câu hỏi nối tiếp được viết lại kèm ngữ cảnh; câu hỏi ngoài phạm vi bị từ chối; thời gian phản hồi khoảng 5–13 giây mỗi câu hỏi.
  - Model `qwen/qwen-2.5-72b-instruct`: Test tích hợp (`RUN_INTEGRATION=1`) đạt và ứng dụng chạy đúng luồng, nhưng rất chậm (khoảng 125–150 giây mỗi câu) và đôi khi không ghi tên file nguồn.
- ℹ️ **Các nhà cung cấp `openai_compatible` khác (Ollama, Groq, OpenAI trực tiếp...):** Đã hỗ trợ qua API chuẩn OpenAI và có test đơn vị giả lập ở `tests/test_llm.py`, nhưng **chưa kiểm thử thực tế**.

> **Lưu ý về tốc độ:** Mỗi câu hỏi gọi LLM 3–4 lần (viết lại câu hỏi, sinh đa truy vấn, kiểm tra grounding, trả lời), nên tốc độ phản hồi phụ thuộc nhiều vào model và nhà cung cấp.

---

## Giới hạn hiện tại

- **Bộ lọc nội dung của Power Automate (AI Builder prompt):** Khi dùng LLM qua Power Automate, bộ lọc nội dung có thể chặn một số câu trả lời liên quan đến chủ đề nhạy cảm (gây lỗi `ResponseContentFiltered`, ứng dụng nhận HTTP `502`). Cách giảm thiểu là hạ **Content moderation level** của prompt trong AI Builder. Hiện ứng dụng chưa có cơ chế tự động gọi lại (retry) khi gặp lỗi.
- **Phạm vi lọc regex:** Bộ lọc ngoài phạm vi và chống prompt injection ở tầng đầu dựa trên regex nên chỉ chặn các mẫu đã liệt kê; các câu hỏi diễn đạt lách khéo vẫn có thể đi qua và khi đó phụ thuộc vào prompt hệ thống cùng bước kiểm tra grounding.
- **Bộ nhớ hội thoại trong RAM:** Lịch sử hội thoại được lưu trong bộ nhớ tiến trình, sẽ mất khi khởi động lại server và không chia sẻ được giữa nhiều worker.
- **Phạm vi dữ liệu mẫu:** Chỉ bao gồm 3 văn bản pháp luật mẫu trong `data/`; các câu hỏi ngoài phạm vi 3 văn bản này sẽ bị từ chối.
- **Đánh giá định lượng:** Chưa có bộ benchmark định lượng để đo lường chất lượng truy xuất (retrieval) và chất lượng câu trả lời.

---

## Miễn trừ trách nhiệm

Dự án phục vụ mục đích học tập và nghiên cứu. Mọi câu trả lời do chatbot tạo ra chỉ mang tính chất tham khảo, không thay thế tư vấn pháp lý chính thức từ luật sư hoặc cơ quan có thẩm quyền.
