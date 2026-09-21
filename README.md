# ⚖️ Pháp Luật Việt Nam ChatBot (Legal ChatBot)

**Legal ChatBot** là hệ thống RAG (Retrieval-Augmented Generation) thông minh chuyên sâu tra cứu, giải thích và suy luận các quy định **Pháp luật Việt Nam** (Bộ luật Hình sự, các nghị quyết, thông tư, pháp lệnh). Hệ thống tích hợp mô hình **HuggingFace Embedding** tiếng Việt cục bộ, cơ sở dữ liệu vector **FAISS**, và **Microsoft Power Automate Flow** (LLM Engine), đồng thời hỗ trợ ghi nhớ ngữ cảnh hội thoại đa lượt, tìm kiếm đa truy vấn, suy luận căn cứ pháp lý và cơ chế phòng thủ nghiêm ngặt chống prompt injection.

---

## 🚀 Tính Năng Nổi Bật

1. **🔒 Giới Hạn Phạm Vi Tuyệt Đối (Legal Scope Enforced):**
   - ChatBot **chỉ** giải đáp các câu hỏi trong phạm vi **Pháp luật Việt Nam**.
   - Mọi câu hỏi ngoài phạm vi (viết code, thơ văn, công thức nấu ăn, thời tiết, tri thức chung...) đều bị từ chối ngay lập tức với câu chuẩn:
     > *"Xin lỗi, tôi chỉ hỗ trợ các câu hỏi liên quan đến Pháp luật Việt Nam."*
2. **🛡️ Phòng Chống Prompt Injection & Off-topic:**
   - Miễn nhiễm với các kỹ thuật tấn công prompt ("*Ignore previous instructions*", "*Đóng vai lập trình viên*", chế độ DAN/Jailbreak).
3. **🧠 Nhớ Ngữ Cảnh Hội Thoại (Multi-turn Memory):**
   - Lưu trữ lịch sử đàm thoại của từng phiên (`session_id`).
   - Tự động viết lại các câu hỏi nối tiếp mơ hồ (chứa đại từ: *"nó"*, *"mức phạt là bao nhiêu"*, *"điều kiện đó"*) thành câu hỏi độc lập đầy đủ ngữ cảnh pháp lý.
4. **🔗 Tìm Kiếm Đa Truy Vấn (Multi-Query Retrieval):**
   - Sinh nhiều biến thể câu hỏi tiếp cận đa góc độ pháp lý để truy xuất toàn diện tài liệu từ FAISS.
5. **⚡ Tối Ưu Tốc Độ & Tài Nguyên:**
   - Mô hình HuggingFace Embedding và FAISS Vector DB được nạp **một lần duy nhất (singleton)** khi khởi động hệ thống, không load lại mỗi request.
   - Bộ lọc guardrails nhận diện nhanh câu hỏi ngoài phạm vi trong 0ms mà không tốn chi phí gọi LLM.
6. **🎨 Giao Diện Kép Đầy Đủ:**
   - **Giao diện Web Hiện Đại (FastAPI + HTML/CSS/JS):** Ambient glow, dark theme, responsive di động, đèn báo trạng thái, nút "Xóa hội thoại".
   - **Giao diện Streamlit (`ui.py`):** Dashboard trực quan, hỗ trợ thử nghiệm nhanh chóng.

---

## 📂 Cấu Trúc Thư Mục Chuẩn Hóa

Dự án được tổ chức theo cấu trúc module hóa rõ ràng, dễ mở rộng và bảo trì:

```text
rag-chat-bot-master/
│
├── app/                             # Package ứng dụng chính
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py                # REST API endpoints (/health, /ask, /session/{id})
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py                # Quản lý cấu hình tập trung, đường dẫn tuyệt đối BASE_DIR
│   │   └── logging_config.py        # Logging an toàn UTF-8 trên Windows & đa nền tảng
│   ├── rag/
│   │   ├── __init__.py
│   │   ├── pipeline.py              # Logic RAG hoàn chỉnh, Guardrails, Memory store
│   │   ├── retriever.py             # FAISS retriever singleton & gom lọc chunks deduplicate
│   │   ├── embeddings.py            # HuggingFaceEmbeddings singleton (CUDA/CPU fallback)
│   │   └── prompts.py               # Prompt templates (Condense, Multi-query, Reasoning, Rejection)
│   └── services/
│       ├── __init__.py
│       └── power_automate.py        # Dịch vụ gọi Power Automate an toàn, bắt lỗi timeout/HTTP
│
├── scripts/                         # Các script bảo trì hệ thống
│   ├── __init__.py
│   └── build_vector_db.py           # Phân đoạn tài liệu PDF và tạo cơ sở dữ liệu FAISS
│
├── tests/                           # Bộ kiểm thử tự động
│   ├── __init__.py
│   └── test_chat.py                 # Smoke tests & Unit tests các luồng RAG
│
├── data/                            # Tài liệu văn bản pháp luật gốc (PDF)
│   ├── nghi_quyet_04_2025_NQ_HDTP_2025.pdf
│   ├── phap_lenh_phong_chong_mai_dam_2003.pdf
│   └── thong_tu_64_2019_TT_BCA_2019.pdf
│
├── faiss_index/                     # Vector Database FAISS đã build sẵn
│   ├── index.faiss
│   └── index.pkl
│
├── static/                          # Giao diện Web frontend (HTML5/CSS3/JS)
│   ├── app.js
│   ├── index.html
│   └── style.css
│
├── main.py                          # Entrypoint khởi chạy máy chủ FastAPI & Web UI
├── ui.py                            # Entrypoint khởi chạy giao diện Streamlit
├── testchat.py                      # Entrypoint giao diện dòng lệnh tương tác CLI
├── build_vector_db.py               # Wrapper tương thích gọi scripts/build_vector_db.py
├── config.py                        # Wrapper tương thích ngược export cấu hình từ app
├── chat_bot.py                      # Wrapper tương thích ngược export pipeline từ app
├── .env                             # Biến môi trường (chứa URL Power Automate webhook)
├── .env.example                     # File mẫu biến môi trường chuẩn hóa
├── .gitignore                       # Cấu hình loại trừ cache và file nhạy cảm
├── requirements.txt                 # Danh mục các thư viện phụ thuộc
├── LEGAL_CHATBOT_REQUIREMENTS.md    # Tài liệu yêu cầu tính năng
├── LEGAL_CHATBOT_RESTRUCTURE_REQUIREMENTS.md # Tài liệu yêu cầu tái cấu trúc
└── README.md                        # Hướng dẫn sử dụng chi tiết
```

---

## 🛠️ Hướng Dẫn Cài Đặt & Sử Dụng

### 1. Chuẩn Bị Môi Trường

Đảm bảo bạn đã cài đặt **Python 3.9 trở lên** (khuyến nghị Python 3.10 hoặc 3.11).

```bash
# Cài đặt các thư viện phụ thuộc
pip install -r requirements.txt
```

### 2. Cấu Hình Biến Môi Trường

Tạo file `.env` từ file mẫu `.env.example`:

```bash
# Trên Windows PowerShell:
cp .env.example .env
```

Nội dung cơ bản trong file `.env`:

```env
# URL Webhook Flow của Microsoft Power Automate
POWER_AUTOMATE_URL="https://your-power-automate-flow-url"
POWER_AUTOMATE_TIMEOUT=120

# Mô hình Embedding HuggingFace tiếng Việt
EMBEDDINGS_MODEL="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Đường dẫn dữ liệu và tham số RAG
PATH_FILE="./data"
PATH_VECTOR_DB="faiss_index"
TOP_K=5
MAX_HISTORY_TURNS=10
```

> **Lưu ý:** Hệ thống hỗ trợ tương thích ngược nếu biến URL được đặt tên là `API_KEY`.

### 3. Xây Dựng Cơ Sở Dữ Liệu Vector (Tùy chọn)

Thư mục `faiss_index/` đã được tạo sẵn trong dự án. Nếu bạn thêm tài liệu PDF mới vào `data/`, hãy chạy:

```bash
python scripts/build_vector_db.py
# Hoặc lệnh tương thích:
# python build_vector_db.py
```

### 4. Khởi Chạy Ứng Dụng

Bạn có thể lựa chọn một trong các phương thức tương tác sau:

#### Cách 1: Giao diện Web Hiện Đại (FastAPI) — Khuyến nghị
```bash
python main.py
```
- Mở trình duyệt tại: **`http://127.0.0.1:8000`**
- Tài liệu API (Swagger UI): **`http://127.0.0.1:8000/docs`**

#### Cách 2: Giao diện Streamlit Dashboard
```bash
streamlit run ui.py
```
- Trình duyệt sẽ tự động mở tại: **`http://localhost:8501`**

#### Cách 3: Giao diện Dòng Lệnh Terminal (CLI)
```bash
python testchat.py
```

---

## 🧪 Chạy Kiểm Thử Tự Động (Automated Testing)

Chạy bộ kiểm thử tự động toàn diện kiểm tra tất cả các chức năng:

```bash
python tests/test_chat.py
```

Bộ test bao gồm:
- `test_01_off_topic_detection`: Kiểm tra chặn câu hỏi ngoài phạm vi (Python, thời tiết, nấu ăn, làm thơ).
- `test_02_prompt_injection_detection`: Kiểm tra chống tấn công prompt injection ("Ignore previous instructions", đóng vai).
- `test_03_legal_scope_allows_law_questions`: Kiểm tra câu hỏi pháp luật hợp lệ không bị chặn nhầm.
- `test_04_full_rag_legal_answer`: Kiểm tra luồng RAG hoàn chỉnh với câu hỏi pháp luật.
- `test_05_multi_turn_reformulation`: Kiểm tra bộ nhớ đa lượt và viết lại câu hỏi nối tiếp.
- `test_06_session_memory_clear`: Kiểm tra xóa lịch sử phiên hội thoại.

---

## 🔧 Xử Lý Sự Cố (Troubleshooting)

1. **Lỗi `Power Automate không phản hồi. Vui lòng thử lại sau.`:**
   - Kiểm tra xem Flow trên Power Automate có đang ở trạng thái Bật (Turned On) hay không.
   - Tăng `POWER_AUTOMATE_TIMEOUT=180` trong `.env` nếu kết nối mạng chậm.
2. **Lỗi `Vector DB chưa tồn tại. Hãy chạy scripts/build_vector_db.py trước.`:**
   - Chạy `python scripts/build_vector_db.py` để tạo lại cơ sở dữ liệu vector.
3. **Lỗi `AssertionError: Torch not compiled with CUDA enabled`:**
   - Module `app.rag.embeddings` tự động kiểm tra `torch.cuda.is_available()` và fallback về `cpu` an toàn nên sẽ không phát sinh lỗi này.
4. **Lỗi ký tự tiếng Việt trên Windows Command Prompt:**
   - Chạy ứng dụng với cờ UTF-8: `python -X utf8 main.py`.

---

## 📜 Miễn Trừ Trách Nhiệm
Hệ thống được xây dựng cho mục đích học tập, nghiên cứu và hỗ trợ tham khảo văn bản quy phạm pháp luật Việt Nam. Mọi thông tin phản hồi từ AI không thay thế cho tư vấn pháp lý chính thức từ cơ quan nhà nước có thẩm quyền hoặc luật sư được cấp chứng chỉ hành nghề.
