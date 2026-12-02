# ⚖️ Vietnamese Legal RAG ChatBot

Chatbot hỏi đáp văn bản pháp luật Việt Nam theo kiến trúc **RAG** (Retrieval-Augmented Generation): tách văn bản luật theo Chương / Mục / Điều, lưu vector bằng **FAISS** với embedding **Hugging Face** đa ngôn ngữ, rồi dùng LLM để viết lại câu hỏi, sinh nhiều truy vấn, kiểm tra tài liệu có đủ căn cứ và trả lời kèm nguồn.

LLM được gọi qua một lớp chung, chọn bằng biến môi trường:

- **API chuẩn OpenAI** (`openai_compatible`): OpenRouter, Ollama chạy trên máy, Groq, OpenAI...
- **Power Automate Flow** (`power_automate`): gửi prompt tới HTTP trigger của một Flow.

---

## Tính năng

- **Chunking theo cấu trúc văn bản luật:** `RecursiveCharacterTextSplitter` ưu tiên tách tại `CHƯƠNG`, `Mục`, `Điều`, khoản, điểm; giữ `source` và vị trí bắt đầu (`start_index`) của từng đoạn.
- **Truy xuất đa truy vấn:** LLM sinh 3 cách diễn đạt khác của câu hỏi, gộp kết quả FAISS (cosine, embedding đã chuẩn hóa) và loại đoạn trùng trước khi đưa vào prompt.
- **Nhớ hội thoại nhiều lượt:** lưu lịch sử theo `session_id`; câu hỏi nối tiếp như "mức phạt là bao nhiêu?" được viết lại thành câu hỏi đầy đủ.
- **Kiểm tra căn cứ (grounding):** trước khi trả lời, LLM xác nhận tài liệu truy xuất có thật sự chứa thông tin cho câu hỏi; nếu không thì từ chối thay vì tự bịa.
- **Lọc nhanh câu hỏi ngoài phạm vi:** một bộ regex chặn các mẫu prompt injection và câu hỏi ngoài pháp luật phổ biến mà không tốn lượt gọi LLM.
- **Giao diện web + REST API:** FastAPI phục vụ trang chat (`static/`) và tài liệu Swagger.

## Kiến trúc

```mermaid
flowchart LR
  Q[Câu hỏi + session_id] --> G{Regex guard}
  G -- ngoài phạm vi --> R1[Từ chối]
  G --> C[Viết lại câu hỏi<br/>theo lịch sử]
  C --> M[Sinh 3 truy vấn]
  M --> F[(FAISS<br/>top-k mỗi truy vấn)]
  F --> D[Gộp, loại trùng,<br/>gắn tên nguồn]
  D --> K{LLM: tài liệu<br/>có căn cứ?}
  K -- NO --> R2[Từ chối: không có trong tài liệu]
  K -- YES --> A[LLM sinh câu trả lời]
  A --> H[Lưu lịch sử phiên]
```

Mỗi bước có gọi LLM đều đi qua `app/services/llm.py` → `call_llm(prompt)`.

## Cấu trúc thư mục

```text
├── app/
│   ├── api/routes.py            # REST API: /health, /ask, /session/{id}
│   ├── core/config.py           # Đọc .env, cấu hình LLM, đường dẫn, tham số RAG
│   ├── core/logging_config.py   # Logging UTF-8
│   ├── rag/pipeline.py          # Guard, memory, viết lại câu hỏi, multi-query, grounding, trả lời
│   ├── rag/retriever.py         # Nạp FAISS một lần, truy xuất và loại trùng
│   ├── rag/embeddings.py        # HuggingFaceEmbeddings (CUDA nếu có, không thì CPU)
│   ├── rag/prompts.py           # Các prompt template
│   └── services/
│       ├── llm.py               # call_llm(): OpenAI-compatible hoặc Power Automate
│       └── power_automate.py    # Gọi HTTP trigger của Power Automate Flow
├── scripts/build_vector_db.py   # Đọc PDF trong data/, chunk, tạo faiss_index/
├── data/                        # 3 văn bản pháp luật mẫu (PDF)
├── static/                      # Giao diện chat (HTML/CSS/JS)
├── tests/                       # pytest: test đơn vị (giả lập LLM, FAISS) + test tích hợp tùy chọn
├── .github/workflows/tests.yml  # Chạy pytest trên GitHub Actions
├── main.py                      # Khởi chạy FastAPI + giao diện web
├── requirements.txt
├── requirements-dev.txt
└── .env.example
```

## Cài đặt và chạy

Yêu cầu Python 3.10 trở lên.

```bash
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

### 1. Chọn LLM

Điền các biến `LLM_*` trong `.env`. Ba cách thường dùng:

| Cách | `LLM_PROVIDER` | `LLM_BASE_URL` | `LLM_API_KEY` | `LLM_MODEL` |
|---|---|---|---|---|
| Ollama trên máy, không cần key | `openai_compatible` | `http://localhost:11434/v1` | để trống | ví dụ `qwen2.5:7b` (chạy `ollama pull qwen2.5:7b` trước) |
| OpenRouter | `openai_compatible` | `https://openrouter.ai/api/v1` | key từ openrouter.ai | model id trên OpenRouter |
| Power Automate Flow | `power_automate` | – | – | – (đặt `POWER_AUTOMATE_URL`) |

Flow Power Automate cần nhận JSON `{"prompt": "..."}` và trả về `{"msg": "..."}`.

### 2. Tạo vector DB

`faiss_index/` không được commit, cần tạo một lần (và tạo lại khi thêm PDF vào `data/`):

```bash
python scripts/build_vector_db.py
```

### 3. Chạy ứng dụng

```bash
python main.py
```

- Giao diện chat: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- `GET /health` cho biết vector DB đã sẵn sàng chưa và đang dùng LLM nào.

## Kiểm thử

```bash
pip install -r requirements-dev.txt
pytest -q
```

- **Test đơn vị** thay LLM và FAISS bằng bản giả, nên chạy được không cần mạng, API key hay vector DB. Chúng kiểm tra: chặn câu hỏi ngoài phạm vi và mẫu prompt injection đã biết, không chặn nhầm câu hỏi pháp luật, bộ lọc grounding chỉ nhận đúng `YES`, luồng RAG đầy đủ, viết lại câu hỏi theo lịch sử, xóa phiên, và lớp `call_llm` gửi đúng cấu hình.
- **Test tích hợp** gọi LLM và FAISS thật, chỉ chạy khi có `.env` và `faiss_index/`:

```bash
RUN_INTEGRATION=1 pytest -q          # PowerShell: $env:RUN_INTEGRATION=1; pytest -q
```

## Giới hạn hiện tại

- Bộ lọc ngoài phạm vi dựa trên regex nên chỉ chặn các mẫu đã liệt kê; câu hỏi lách khéo vẫn có thể đi qua và khi đó chỉ còn prompt + bước kiểm tra căn cứ bảo vệ.
- Lịch sử hội thoại lưu trong bộ nhớ của tiến trình, mất khi khởi động lại và không chia sẻ giữa nhiều worker.
- Dữ liệu mẫu chỉ gồm 3 văn bản; câu hỏi ngoài các văn bản này sẽ bị từ chối.
- Chưa có bộ đánh giá định lượng chất lượng truy xuất và câu trả lời.

## Miễn trừ trách nhiệm

Dự án phục vụ học tập và nghiên cứu. Câu trả lời của chatbot chỉ để tham khảo, không thay thế tư vấn pháp lý của luật sư hoặc cơ quan có thẩm quyền.
