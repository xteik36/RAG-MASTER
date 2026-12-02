# Vietnamese Legal RAG ChatBot

[![tests](https://github.com/xteik36/RAG-MASTER/actions/workflows/tests.yml/badge.svg)](https://github.com/xteik36/RAG-MASTER/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688?logo=fastapi&logoColor=white)
![FAISS](https://img.shields.io/badge/Vector%20DB-FAISS-0467DF)

Hệ thống hỏi đáp văn bản pháp luật Việt Nam xây dựng theo kiến trúc **RAG (Retrieval-Augmented Generation)**. Ứng dụng đọc 10 văn bản pháp luật thuộc 5 lĩnh vực, tách theo cấu trúc **Chương / Mục / Điều**, lập chỉ mục vector bằng **FAISS** (hỗ trợ embedding chạy trên máy qua **Hugging Face** hoặc API `/v1/embeddings` chuẩn OpenAI), và kết hợp LLM cho các bước viết lại câu hỏi, sinh đa truy vấn, kiểm tra căn cứ tài liệu (grounding) trước khi trả lời kèm nguồn trích dẫn.

---

## Mục lục

- [Tính năng nổi bật](#tính-năng-nổi-bật)
- [Kiến trúc hệ thống](#kiến-trúc-hệ-thống)
- [Công nghệ & Dữ liệu](#công-nghệ--dữ-liệu)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Cài đặt và chạy](#cài-đặt-và-chạy)
- [API Endpoints](#api-endpoints)
- [Kiểm thử & Trạng thái kiểm chứng](#kiểm-thử--trạng-thái-kiểm-chứng)
- [Giới hạn hiện tại](#giới-hạn-hiện-tại)
- [Miễn trừ trách nhiệm](#miễn-trừ-trách-nhiệm)

---

## Tính năng nổi bật

- **Chunking theo cấu trúc văn bản luật:** Đọc đệ quy tài liệu PDF và DOCX trong các thư mục chủ đề con qua Unstructured; dùng `RecursiveCharacterTextSplitter` (`chunk_size=1200`, `chunk_overlap=200`) ưu tiên tách tại `CHƯƠNG`, `Mục`, `Điều`, khoản, điểm; lưu kèm metadata `source` (đường dẫn tương đối, ví dụ `hinh_su/...pdf`), `topic` (tên thư mục chủ đề) và `start_index`.
- **Embedding linh hoạt (`EMBEDDINGS_PROVIDER`):** Chuyển đổi qua biến môi trường giữa `huggingface` (mặc định, `sentence-transformers` chạy trên máy) và `openai_compatible` (API `/v1/embeddings` chuẩn OpenAI). Khi build, hệ thống ghi provider, model và số chiều vào `faiss_index/embeddings.json`; nếu nạp index bằng cấu hình khác sẽ báo lỗi rõ ràng (HTTP `503`) yêu cầu xoá `faiss_index/` và build lại.
- **Truy xuất đa truy vấn (Multi-Query Retrieval):** LLM sinh 3 biến thể truy vấn từ các góc độ pháp lý khác nhau, truy xuất top-`k` từ FAISS (độ tương đồng cosine trên embedding đã chuẩn hóa), gộp kết quả, loại bỏ đoạn trùng lặp, gắn nhãn `[Nguồn: tên_file]` và gom danh sách nguồn trích dẫn (`sources`).
- **Nhớ hội thoại nhiều lượt & viết lại câu hỏi:** Lưu lịch sử trò chuyện theo `session_id` trong RAM phía server (tối đa `MAX_HISTORY_TURNS` lượt); các câu hỏi nối tiếp (ví dụ *"mức phạt là bao nhiêu?"*) được viết lại thành câu hỏi độc lập, đầy đủ ngữ cảnh trước khi truy xuất.
- **Kiểm tra căn cứ (Grounding Filter):** Trước khi sinh câu trả lời, LLM đánh giá các đoạn tài liệu truy xuất có chứa thông tin trực tiếp cho câu hỏi hay không (`YES`/`NO`); nếu không đủ căn cứ, hệ thống từ chối trả lời thay vì suy diễn.
- **Lọc nhanh câu hỏi ngoài phạm vi:** Bộ quy tắc regex chặn sớm các câu hỏi ngoài lĩnh vực pháp luật và các mẫu prompt injection phổ biến mà không tốn lượt gọi LLM.
- **Lớp gọi LLM thống nhất:** Toàn bộ lời gọi LLM đi qua `app/services/llm.py` (`call_llm(prompt)`), cho phép chuyển đổi qua biến môi trường giữa:
  - `power_automate`: gọi HTTP trigger của Power Automate Flow.
  - `openai_compatible`: hỗ trợ các API chuẩn OpenAI Chat Completions (đã kiểm thử thực tế qua OpenRouter; các nhà cung cấp khác như Ollama, Groq, OpenAI trực tiếp *chưa kiểm thử thực tế*).
- **REST API (kèm SSE) & Giao diện web (`static/`, HTML/CSS/JS thuần):**
  - FastAPI cung cấp Swagger UI, endpoint `/ask` (hàm đồng bộ chạy trong threadpool để không chặn event loop), `/ask/stream` (Server-Sent Events báo tiến trình từng bước), `/feedback` và `/documents/<đường dẫn>`.
  - Giao diện chat hiển thị tiến trình theo từng bước (qua `/ask/stream`) thay cho dấu ba chấm; thẻ nguồn trích dẫn dưới câu trả lời cho phép bấm xem đoạn trích và mở văn bản gốc; render Markdown bằng `marked` + `DOMPurify` (tải từ CDN jsDelivr, khi không có mạng sẽ hiển thị văn bản thô).
  - Lưu tối đa 30 cuộc trò chuyện trong `localStorage` kèm danh sách ở sidebar và nút xoá từng cuộc; có nút Sao chép, Hỏi lại, đánh giá 👍/👎 (gửi `/feedback`); hiển thị lỗi thân thiện kèm nút Thử lại; 3 chip gợi ý câu hỏi tiếp theo (cố định) sau mỗi câu trả lời có nguồn; dòng lưu ý *"Thông tin chỉ mang tính tham khảo, không thay thế tư vấn của luật sư."*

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

> Tất cả các bước sử dụng LLM (viết lại câu hỏi, sinh đa truy vấn, kiểm tra grounding, sinh câu trả lời) đều đi qua một điểm duy nhất: `app/services/llm.py` → `call_llm(prompt)`. Khi gọi `POST /ask/stream`, pipeline phát sự kiện SSE `step` (`reformulate`, `multi_query`, `retrieve`, `grounding`, `generate`) trước mỗi bước.

---

## Công nghệ & Dữ liệu

### Ngăn xếp công nghệ

| Thành phần | Công nghệ / Thư viện |
|---|---|
| Backend & API | FastAPI, Uvicorn, Pydantic (hỗ trợ SSE qua `StreamingResponse`) |
| Frontend | HTML / CSS / JavaScript thuần (`static/`), `marked` + `DOMPurify` (CDN jsDelivr, fallback văn bản thô) |
| Xử lý tài liệu & RAG | LangChain, `unstructured` (`unstructured[pdf]`, đọc PDF & DOCX), `langchain-text-splitters` |
| Embedding | `EMBEDDINGS_PROVIDER`: `huggingface` (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, tự chọn CUDA/CPU) hoặc `openai_compatible` (API `/v1/embeddings` chuẩn OpenAI) |
| Vector Database | FAISS (`faiss-cpu`, `DistanceStrategy.COSINE`, normalize embeddings, kiểm tra khớp cấu hình qua `faiss_index/embeddings.json`) |
| Tích hợp LLM | Power Automate Flow (`requests`) hoặc OpenAI-compatible API (`openai` SDK) |
| Kiểm thử & CI | `pytest`, `httpx`, GitHub Actions (Python 3.11) |

### Dữ liệu pháp luật

Thư mục `data/` gồm **10 văn bản pháp luật** chia theo **5 thư mục chủ đề**, khi build tạo ra **2840 chunks**:

| Thư mục chủ đề | Văn bản |
|---|---|
| `hinh_su/` | Bộ luật Hình sự hợp nhất (VBHN 135/VBHN-VPQH, 2025), Bộ luật Tố tụng hình sự hợp nhất (2026), Nghị quyết 04/2025/NQ-HĐTP, Thông tư 64/2019/TT-BCA |
| `hanh_chinh/` | Luật Xử lý vi phạm hành chính hợp nhất (VBHN 171/VBHN-VPQH, 2026), Nghị định 144/2021/NĐ-CP, Pháp lệnh phòng, chống mại dâm 2003 |
| `giao_thong/` | Luật Trật tự, an toàn giao thông đường bộ hợp nhất (VBHN 55/VBHN-VPQH, 2026) |
| `dan_su/` | Bộ luật Dân sự 2015 (`.docx`) |
| `lao_dong/` | Bộ luật Lao động 2019 (`.docx`) |

- 4 văn bản hợp nhất được tải từ Cổng thông tin điện tử Chính phủ (`datafiles.chinhphu.vn`).
- Bộ luật Dân sự 2015, Bộ luật Lao động 2019 và Nghị định 144/2021/NĐ-CP là bản gốc (có thể chưa bao gồm các lần sửa đổi sau). Hiện chưa có Luật Hôn nhân và gia đình.
- Script `scripts/build_vector_db.py` đọc đệ quy các thư mục con (PDF, DOCX qua Unstructured), lưu metadata `source` dạng đường dẫn tương đối (ví dụ `hinh_su/...pdf`) và `topic` là tên thư mục. Bước đọc tài liệu trên CPU mất khoảng **10 phút** với bộ dữ liệu này.

---

## Cấu trúc thư mục

```text
├── app/
│   ├── api/
│   │   └── routes.py            # REST API: /health, /ask, /ask/stream, /feedback, /session/{id}
│   ├── core/
│   │   ├── config.py            # Đọc .env, quản lý cấu hình LLM, embedding, đường dẫn, tham số RAG
│   │   └── logging_config.py    # Cấu hình logging UTF-8
│   ├── rag/
│   │   ├── context.py           # Ghép context [Nguồn: ...] cho LLM và gom danh sách sources
│   │   ├── embeddings.py        # Embedding (huggingface / openai_compatible) và kiểm tra embeddings.json
│   │   ├── pipeline.py          # Regex guard, session memory, reformulation, multi-query, grounding, SSE steps
│   │   ├── prompts.py           # Các prompt template và câu từ chối chuẩn
│   │   └── retriever.py         # Singleton FAISS retriever, kiểm tra khớp index, truy xuất và khử trùng lặp
│   └── services/
│       ├── llm.py               # call_llm(): điều phối openai_compatible hoặc power_automate
│       └── power_automate.py    # Gọi HTTP trigger của Power Automate Flow an toàn
├── data/                        # 10 văn bản pháp luật (PDF, DOCX) chia 5 thư mục chủ đề
│   ├── hinh_su/
│   ├── hanh_chinh/
│   ├── giao_thong/
│   ├── dan_su/
│   └── lao_dong/
├── eval/
│   └── test_questions.json      # Bộ 42 câu hỏi kiểm thử kèm văn bản nguồn, Điều kỳ vọng, ý chính
├── scripts/
│   └── build_vector_db.py       # Đọc đệ quy PDF/DOCX trong data/, chunking và lưu faiss_index/
├── static/                      # Giao diện chat thuần HTML/CSS/JS (index.html, app.js, style.css)
├── tests/
│   ├── conftest.py
│   ├── test_api.py              # Test đơn vị sources, sự kiện từng bước và /ask, /ask/stream, /feedback
│   ├── test_chat.py             # Test đơn vị RAG pipeline + 1 test tích hợp tùy chọn (RUN_INTEGRATION=1)
│   ├── test_embeddings.py       # Test đơn vị EMBEDDINGS_PROVIDER và kiểm tra khớp embeddings.json
│   └── test_llm.py              # Test đơn vị lớp gọi LLM (giả lập SDK)
├── .github/workflows/tests.yml  # CI chạy pytest trên GitHub Actions (Python 3.11)
├── main.py                      # Entrypoint khởi chạy FastAPI, mount /documents và static frontend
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

### 2. Cấu hình nhà cung cấp LLM và Embedding

Mở file `.env` và cấu hình các biến tương ứng với nhà cung cấp bạn muốn dùng:

| Nhà cung cấp LLM | `LLM_PROVIDER` | `LLM_BASE_URL` | `LLM_API_KEY` | `LLM_MODEL` | Ghi chú |
|---|---|---|---|---|---|
| **Power Automate Flow** | `power_automate` | – | – | – | Đặt `POWER_AUTOMATE_URL`. Đã chạy và kiểm chứng thực tế. |
| **Ollama (máy cục bộ)** | `openai_compatible` | `http://localhost:11434/v1` | để trống | ví dụ `qwen2.5:7b` | Hỗ trợ qua API chuẩn OpenAI (*chưa kiểm thử thực tế*). |
| **OpenRouter** | `openai_compatible` | `https://openrouter.ai/api/v1` | key OpenRouter | ví dụ `openai/gpt-4o-mini` | Đã chạy thử thực tế qua API chuẩn OpenAI (gợi ý model `openai/gpt-4o-mini`). |

> Khi dùng `power_automate`, Flow cần nhận JSON dạng `{"prompt": "..."}` và trả về JSON dạng `{"msg": "..."}` (cũng hỗ trợ fallback các khóa `answer`, `output`, `text` hoặc plain text).

Đối với **Embedding** (`EMBEDDINGS_PROVIDER`):
- `huggingface` *(mặc định)*: chạy model `sentence-transformers` trên máy (mặc định `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`), không cần API key.
- `openai_compatible`: gọi API `/v1/embeddings` chuẩn OpenAI qua `EMBEDDINGS_BASE_URL`, `EMBEDDINGS_API_KEY`, `EMBEDDINGS_MODEL`, `EMBEDDINGS_BATCH_SIZE` (đã chạy thật `openai/text-embedding-3-small` qua OpenRouter; Ollama embedding *chưa kiểm thử*).
- Mỗi khi đổi `EMBEDDINGS_PROVIDER` hoặc `EMBEDDINGS_MODEL`, cần xoá `faiss_index/` và build lại.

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
| `EMBEDDINGS_PROVIDER` | `huggingface` | Chọn nguồn embedding: `huggingface` \| `openai_compatible` |
| `EMBEDDINGS_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Tên model embedding |
| `EMBEDDINGS_BASE_URL` | `http://localhost:11434/v1` | Endpoint API chuẩn OpenAI `/v1/embeddings` (khi dùng `openai_compatible`) |
| `EMBEDDINGS_API_KEY` | *(trống)* | API key cho `openai_compatible` embedding |
| `EMBEDDINGS_BATCH_SIZE` | `64` | Số văn bản gửi mỗi lô tới API embedding |
| `PATH_FILE` | `./data` | Thư mục chứa tài liệu đầu vào (PDF, DOCX, đọc đệ quy thư mục con) |
| `PATH_VECTOR_DB` | `faiss_index` | Thư mục lưu / nạp chỉ mục FAISS và `embeddings.json` |
| `TOP_K` | `5` | Số lượng chunk truy xuất cho mỗi truy vấn |
| `MAX_HISTORY_TURNS` | `10` | Số lượt hội thoại tối đa lưu trong bộ nhớ mỗi phiên |

</details>

### 3. Xây dựng Vector DB

Thư mục `faiss_index/` không được commit vào repository. Chạy lệnh sau một lần để tạo chỉ mục (và chạy lại sau khi xóa `faiss_index/` nếu bạn thêm tài liệu mới vào `data/` hoặc đổi cấu hình embedding). Với bộ 10 văn bản hiện tại, bước đọc tài liệu trên CPU mất khoảng 10 phút:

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
| `GET` | `/health` | Kiểm tra trạng thái Vector DB (`vector_db_ready`), cấu hình LLM (`llm_provider`, `llm_model`, `llm_configured`) và cấu hình embedding (`embeddings_provider`, `embeddings_model`) |
| `POST` | `/ask` | Gửi câu hỏi qua RAG pipeline (hàm đồng bộ chạy trong threadpool, không chặn event loop); trả về `answer`, `reformulated_question`, `session_id` và `sources` (`[{file, url, excerpts}]`, gom theo văn bản, đoạn trích ≤ ~400 ký tự; rỗng khi bị từ chối) |
| `POST` | `/ask/stream` | Trả về Server-Sent Events (`text/event-stream`): các sự kiện `step` (`reformulate`, `multi_query`, `retrieve`, `grounding`, `generate`, kèm `label` tiếng Việt), sau đó là `result` (cùng cấu trúc với `/ask`) hoặc `error` (`{status, message}`) |
| `POST` | `/feedback` | Ghi nhận đánh giá `{session_id, question, answer, rating: "up" \| "down"}` thành một dòng JSON vào `logs/feedback.jsonl` (thư mục `logs/` không commit) |
| `GET` | `/documents/<đường dẫn>` | Phục vụ file văn bản gốc trong `data/` để mở trực tiếp từ thẻ nguồn trích dẫn |
| `DELETE` | `/session/{session_id}` | Xóa toàn bộ lịch sử hội thoại trong RAM của một phiên (`session_id`) |

> Nếu `faiss_index/embeddings.json` không khớp với `EMBEDDINGS_PROVIDER` / `EMBEDDINGS_MODEL` đang cấu hình, API trả về HTTP `503` kèm hướng dẫn xoá `faiss_index/` và build lại.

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

# Chạy bộ test đơn vị (giả lập LLM, FAISS và embedding API, không cần mạng hay API key)
pytest -q
```

Chạy thêm **1 test tích hợp** (gọi LLM và FAISS thật, yêu cầu đã có `.env` và `faiss_index/`):

```bash
# Linux / macOS
RUN_INTEGRATION=1 pytest -q

# Windows PowerShell
$env:RUN_INTEGRATION=1; pytest -q
```

### Trạng thái đã kiểm chứng thực tế

- ✅ **CI (GitHub Actions):** Workflow `.github/workflows/tests.yml` chạy **42 test đơn vị** trên Python 3.11 (giả lập LLM, FAISS và embedding API), hiện đang đạt. Các test kiểm tra: chặn câu hỏi ngoài phạm vi & mẫu prompt injection đã biết, không chặn nhầm câu hỏi pháp luật, bộ lọc grounding chỉ chấp nhận đúng `YES`, luồng RAG đầy đủ & sự kiện từng bước, gom nguồn trích dẫn (`sources`), các endpoint `/health`, `/ask`, `/ask/stream`, `/feedback`, `/session/{id}`, lớp `call_llm`, và cấu hình `EMBEDDINGS_PROVIDER` cùng cơ chế kiểm tra `embeddings.json`.
- ✅ **Test tích hợp (`RUN_INTEGRATION=1`):** 1 test tích hợp tùy chọn; đã chạy đạt với LLM qua Power Automate và qua OpenRouter (model `qwen/qwen-2.5-72b-instruct`).
- ✅ **Embedding & bộ dữ liệu mới (10 văn bản, 2840 chunks):**
  - `openai_compatible` với `openai/text-embedding-3-small` qua OpenRouter: đã build thành công (**2840 vector, 1536 chiều**) và chạy hỏi đáp thực tế cùng `openai/gpt-4o-mini`.
  - `huggingface` (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`): đã build thành công bộ dữ liệu mới (**2840 chunks**), nhưng **ứng dụng chưa chạy thử hỏi đáp với index này**.
  - Ollama embedding: **chưa kiểm thử thực tế**.
- ✅ **Chạy ứng dụng thực tế với Power Automate:** Endpoint `/health` phản hồi chính xác; câu trả lời có trích dẫn nguồn tài liệu; câu hỏi nối tiếp được viết lại kèm ngữ cảnh hội thoại; câu hỏi ngoài phạm vi (ví dụ *"Viết cho tôi một bài thơ"*) bị từ chối đúng quy định.
- ✅ **Chạy ứng dụng thực tế với OpenRouter (`openai_compatible`):**
  - Model `openai/gpt-4o-mini`: Chạy ứng dụng thật đạt; `/health` phản hồi đúng provider và model; câu trả lời có trích nguồn; câu hỏi nối tiếp được viết lại kèm ngữ cảnh; câu hỏi ngoài phạm vi bị từ chối; thời gian phản hồi khoảng 5–13 giây mỗi câu hỏi.
  - Model `qwen/qwen-2.5-72b-instruct`: Test tích hợp (`RUN_INTEGRATION=1`) đạt và ứng dụng chạy đúng luồng, nhưng rất chậm (khoảng 125–150 giây mỗi câu) và đôi khi không ghi tên file nguồn.
- 📝 **Bộ câu hỏi đánh giá (`eval/test_questions.json`):** Gồm **42 câu hỏi** phủ 5 lĩnh vực (hình sự, hành chính, giao thông, dân sự, lao động), 3 chuỗi hội thoại nối tiếp, 5 câu ngoài phạm vi và 4 câu pháp luật không có trong tài liệu, kèm văn bản nguồn, Điều kỳ vọng và ý chính. Hiện **chưa có script chạy tự động**; mới chạy thủ công **5 câu** với `openai/gpt-4o-mini` + `openai/text-embedding-3-small`: **4 câu đúng, 1 câu sai**. Câu sai là câu hỏi tình huống dài về hành vi trộm điện thoại (kỳ vọng Điều 173 Bộ luật Hình sự) — tìm kiếm thuần vector kéo về các tội liên quan đến viễn thông nên bot trả lời không có thông tin.
- ℹ️ **Các nhà cung cấp `openai_compatible` khác (Ollama, Groq, OpenAI trực tiếp...):** Đã hỗ trợ qua API chuẩn OpenAI và có test đơn vị giả lập, nhưng **chưa kiểm thử thực tế** (cả LLM lẫn embedding).

> **Lưu ý về tốc độ:** Mỗi câu hỏi gọi LLM 3–4 lần (viết lại câu hỏi, sinh đa truy vấn, kiểm tra grounding, trả lời), nên tốc độ phản hồi phụ thuộc nhiều vào model và nhà cung cấp.

---

## Giới hạn hiện tại

- **Chỉ dùng tìm kiếm vector, chưa có hybrid search hay reranking:** Hệ thống mới truy xuất bằng độ tương đồng vector (FAISS), chưa kết hợp tìm kiếm từ khóa (BM25) hay reranking. Các câu hỏi tình huống dài có thể truy xuất nhầm điều luật (như trường hợp câu hỏi trộm điện thoại kỳ vọng Điều 173 BLHS bị kéo sang các tội liên quan đến viễn thông và bị từ chối).
- **Phạm vi và tính cập nhật của dữ liệu:** Kho dữ liệu gồm 10 văn bản thuộc 5 lĩnh vực; chưa có Luật Hôn nhân và gia đình cũng như nhiều văn bản chuyên ngành khác. Bộ luật Dân sự 2015, Bộ luật Lao động 2019 và Nghị định 144/2021/NĐ-CP là bản gốc nên có thể chưa bao gồm các lần sửa đổi, bổ sung sau này.
- **Bộ nhớ hội thoại trong RAM:** Lịch sử hội thoại phía server được lưu trong bộ nhớ tiến trình, sẽ mất khi khởi động lại server và không chia sẻ được giữa nhiều worker (lịch sử hiển thị trên trình duyệt vẫn còn nhờ `localStorage`).
- **Chưa có script đánh giá tự động:** Đã có bộ 42 câu hỏi mẫu tại `eval/test_questions.json`, nhưng chưa có script tự động chạy và tổng hợp kết quả định lượng trên toàn bộ bộ câu hỏi.
- **Bộ lọc nội dung của Power Automate (AI Builder prompt):** Khi dùng LLM qua Power Automate, bộ lọc nội dung có thể chặn một số câu trả lời liên quan đến chủ đề nhạy cảm (gây lỗi `ResponseContentFiltered`, ứng dụng nhận HTTP `502`). Cách giảm thiểu là hạ **Content moderation level** của prompt trong AI Builder. Hiện ứng dụng chưa có cơ chế tự động gọi lại (retry) khi gặp lỗi.
- **Phạm vi lọc regex:** Bộ lọc ngoài phạm vi và chống prompt injection ở tầng đầu dựa trên regex nên chỉ chặn các mẫu đã liệt kê; các câu hỏi diễn đạt lách khéo vẫn có thể đi qua và khi đó phụ thuộc vào prompt hệ thống cùng bước kiểm tra grounding.

---

## Miễn trừ trách nhiệm

Dự án phục vụ mục đích học tập và nghiên cứu. Mọi câu trả lời do chatbot tạo ra chỉ mang tính chất tham khảo, không thay thế tư vấn pháp lý chính thức từ luật sư hoặc cơ quan có thẩm quyền.
