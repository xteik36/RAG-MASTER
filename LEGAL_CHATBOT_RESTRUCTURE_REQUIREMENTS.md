# Yêu cầu tái cấu trúc Project Legal ChatBot

## 1. Mục tiêu

Tái cấu trúc lại project **Legal ChatBot / Pháp Luật Việt Nam ChatBot** hiện tại theo hướng sạch, dễ maintain và rõ ràng hơn, nhưng phải đảm bảo:

> **Logic hiện tại không thay đổi và toàn bộ các flow/function đang hoạt động vẫn phải chạy đúng sau khi tái cấu trúc.**

Đặc biệt không được vì mục đích "clean project" mà tự ý thay đổi RAG pipeline, model, API, prompt behavior hoặc cách hệ thống xử lý câu hỏi.

---

# 2. Cấu trúc project hiện tại

Project hiện tại có các thành phần chính tương tự:

```text
rag-chat-bot-master/
│
├── __pycache__/
│   ├── chat_bot.cpython-311.pyc
│   ├── config.cpython-311.pyc
│   ├── main.cpython-311.pyc
│   └── testchat.cpython-311.pyc
│
├── data/
│   ├── *.pdf
│   └── ...
│
├── faiss_index/
│   ├── index.faiss
│   └── index.pkl
│
├── static/
│
├── .env
├── .env.example
├── .gitignore
├── build_vector_db.py
├── chat_bot.py
├── config.py
├── main.py
├── README.md
├── requirements.txt
├── testchat.py
├── ui.py
└── LEGAL_CHATBOT_REQUIREMENTS.md
```

Hãy **kiểm tra trực tiếp toàn bộ project thực tế** trước khi thay đổi. Cấu trúc phía trên chỉ là cấu trúc quan sát được và không được xem là danh sách tuyệt đối.

---

# 3. Nguyên tắc quan trọng nhất

## KHÔNG ĐƯỢC THAY ĐỔI LOGIC

Trước khi di chuyển hoặc xóa bất kỳ file nào:

1. Đọc toàn bộ source code liên quan.
2. Xác định dependency giữa các file.
3. Xác định entry point.
4. Xác định các import.
5. Xác định các file được runtime sử dụng.
6. Xác định các file được FastAPI/UI sử dụng.
7. Xác định các file liên quan đến FAISS.
8. Xác định các file liên quan đến HuggingFace Embedding.
9. Xác định các file liên quan đến Power Automate.
10. Xác định các file liên quan đến `.env`.
11. Xác định các file được dùng để build Vector DB.
12. Chỉ sau đó mới tiến hành tái cấu trúc.

Không được chỉ nhìn tên file rồi kết luận file đó không cần thiết.

---

# 4. Mục tiêu cấu trúc mới

Có thể tổ chức project theo hướng:

```text
rag-chat-bot-master/
│
├── app/
│   ├── __init__.py
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   └── logging_config.py
│   │
│   ├── rag/
│   │   ├── __init__.py
│   │   ├── pipeline.py
│   │   ├── retriever.py
│   │   ├── embeddings.py
│   │   └── prompts.py
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   └── power_automate.py
│   │
│   └── web/
│       ├── __init__.py
│       └── ...
│
├── scripts/
│   └── build_vector_db.py
│
├── data/
│   └── *.pdf
│
├── faiss_index/
│   ├── index.faiss
│   └── index.pkl
│
├── static/
│   └── ...
│
├── tests/
│   └── ...
│
├── main.py
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
└── LEGAL_CHATBOT_REQUIREMENTS.md
```

**Lưu ý:** Đây chỉ là cấu trúc mục tiêu tham khảo.

Không bắt buộc phải áp dụng chính xác cấu trúc trên nếu việc đó khiến project phải thay đổi logic hoặc tạo ra dependency không cần thiết.

Ưu tiên:

> **Ổn định và bảo toàn behavior > cấu trúc đẹp.**

---

# 5. Phân loại file

## 5.1. Source code

Các file Python thực sự thuộc project phải được giữ lại và đặt vào vị trí hợp lý.

Ví dụ:

```text
config.py
chat_bot.py
main.py
build_vector_db.py
ui.py
```

Cần phân tích chức năng thực tế của từng file trước khi quyết định:

- giữ nguyên;
- đổi tên;
- di chuyển;
- merge;
- hoặc xóa.

---

# 6. `__pycache__` và `.pyc`

Các file như:

```text
__pycache__/
chat_bot.cpython-311.pyc
config.cpython-311.pyc
main.cpython-311.pyc
testchat.cpython-311.pyc
```

là Python bytecode cache và **không phải source code chính của project**.

Nếu chúng không cần thiết cho runtime hiện tại:

- Xóa `__pycache__/`.
- Không commit `.pyc`.
- Đảm bảo `.gitignore` có:

```gitignore
__pycache__/
*.py[cod]
*$py.class
```

Không cần phục hồi hoặc di chuyển các file `.pyc`.

---

# 7. `testchat.py`

Đây là file cần đặc biệt cẩn thận.

`testchat.py` có thể chứa logic thử nghiệm nhưng cũng đang là nơi tham chiếu quan trọng cho:

- HuggingFace Embedding;
- Retriever;
- Multi-query;
- Prompt;
- Conversational context;
- RAG flow.

Do đó:

> **Không được xóa `testchat.py` chỉ vì tên file có chữ "test".**

Trước tiên phải kiểm tra xem logic trong đó đã được chuyển đầy đủ sang module production hay chưa.

Nếu logic đã được tích hợp hoàn toàn vào production code:

- Có thể chuyển phần test cần thiết sang `tests/`.
- Có thể archive/remove phần code thử nghiệm dư thừa.

Nhưng phải đảm bảo behavior của ChatBot không thay đổi.

Nếu `testchat.py` vẫn là nguồn logic duy nhất cho một phần pipeline thì phải giữ lại hoặc migrate logic trước khi xóa.

---

# 8. `build_vector_db.py`

File build Vector DB phải tiếp tục tồn tại dưới một vị trí rõ ràng, ví dụ:

```text
scripts/build_vector_db.py
```

hoặc:

```text
build_vector_db.py
```

Tùy cấu trúc cuối cùng.

Không được thay đổi:

- nguồn dữ liệu;
- cách load PDF;
- cách chunk;
- embedding model;
- FAISS;
- metadata;
- output Vector DB;

nếu không có yêu cầu riêng.

Sau khi di chuyển file, phải cập nhật tất cả import/path liên quan.

---

# 9. `faiss_index/`

Không được xóa:

```text
faiss_index/
├── index.faiss
└── index.pkl
```

nếu đây là Vector DB hiện tại đang được ChatBot sử dụng.

Đây là runtime data của RAG.

Không rebuild hoặc thay đổi Vector DB chỉ để phục vụ refactor.

---

# 10. `data/`

Thư mục:

```text
data/
```

chứa các tài liệu PDF được sử dụng để xây dựng Knowledge Base/Vector DB.

Không xóa các file PDF chỉ vì chúng không phải source code.

Cần xác định:

- file nào đang được `build_vector_db.py` sử dụng;
- file nào thực sự thuộc Knowledge Base;
- file nào là file rác/không liên quan.

Chỉ xóa tài liệu khi có đủ bằng chứng rằng tài liệu đó không thuộc project.

Nếu không chắc chắn:

> **Không xóa.**

---

# 11. `static/`

Kiểm tra `static/` có được:

- FastAPI;
- UI;
- HTML;
- CSS;
- JavaScript;
- image;
- frontend

sử dụng hay không.

Nếu có dependency:

```python
StaticFiles(...)
```

hoặc:

```text
/static/...
```

thì phải giữ và cập nhật path nếu di chuyển.

Không xóa chỉ vì thư mục không có `.py`.

---

# 12. `.env`

Giữ:

```text
.env
```

nếu application đang sử dụng environment variables.

Đặc biệt kiểm tra các biến liên quan đến:

- Power Automate URL;
- API key;
- HuggingFace;
- LLM;
- embedding;
- FAISS path;
- timeout;
- các configuration khác.

**Không được expose giá trị secret trong source code, README hoặc log.**

---

# 13. `.env.example`

Giữ và cập nhật:

```text
.env.example
```

để phản ánh các biến environment thực sự cần thiết.

Ví dụ:

```env
POWER_AUTOMATE_URL=
POWER_AUTOMATE_TIMEOUT=120

EMBEDDING_MODEL=
VECTOR_DB_PATH=./faiss_index
```

Không đưa secret thật vào `.env.example`.

---

# 14. `requirements.txt`

Sau khi tái cấu trúc:

- Kiểm tra dependency nào thực sự được sử dụng.
- Không tự ý xóa package chỉ vì chưa thấy import ở một file.
- Kiểm tra toàn bộ project trước khi loại dependency.
- Nếu thêm UI framework hoặc package mới thì cập nhật `requirements.txt`.
- Loại package chỉ khi chắc chắn không còn dependency runtime/test.

Mục tiêu là requirements phản ánh project thực tế.

---

# 15. `README.md`

Cập nhật README theo cấu trúc mới.

README phải hướng dẫn:

```text
1. Cài đặt environment
2. Cài dependencies
3. Cấu hình .env
4. Build Vector DB
5. Chạy server
6. Mở giao diện
7. Test API
8. Troubleshooting
```

Nếu entry point thay đổi, README phải cập nhật command chạy.

---

# 16. `LEGAL_CHATBOT_REQUIREMENTS.md`

File này là tài liệu yêu cầu của project.

Có thể giữ ở root:

```text
LEGAL_CHATBOT_REQUIREMENTS.md
```

Không đưa file này vào package runtime.

---

# 17. Xóa file không liên quan

Mục tiêu là loại bỏ các file thực sự không còn liên quan tới project.

Có thể xem xét xóa:

```text
__pycache__/
*.pyc
```

và các file:

- temporary;
- debug output;
- generated cache;
- notebook không còn sử dụng;
- file backup;
- file duplicate;
- file thử nghiệm đã được thay thế;
- artifact không được runtime sử dụng.

Tuy nhiên:

> **Không xóa dựa trên tên file.**

Trước khi xóa phải kiểm tra:

```text
Who imports this file?
Who reads this file?
Is it referenced by README?
Is it referenced by configuration?
Is it used at runtime?
Is it used to build FAISS?
Is it used by the UI?
Is it used by FastAPI?
Is it used by tests?
```

---

# 18. Kiểm tra import sau khi di chuyển

Sau khi restructure, phải kiểm tra toàn bộ import.

Ví dụ nếu:

```python
from config import ...
```

được chuyển thành:

```python
from app.core.config import ...
```

thì phải cập nhật toàn bộ nơi sử dụng.

Không để xảy ra:

```text
ModuleNotFoundError
ImportError
Circular import
```

---

# 19. Kiểm tra path

Đặc biệt kiểm tra các path:

```text
data/
faiss_index/
static/
.env
```

Không sử dụng path phụ thuộc vào current working directory nếu có thể tránh.

Ưu tiên path dựa trên project root hoặc cấu hình rõ ràng.

Ví dụ:

```python
PROJECT_ROOT = Path(__file__).resolve().parents[...]
```

Nhưng không được thay đổi behavior của application.

---

# 20. Dependency graph

Trước khi refactor, hãy tạo dependency map nội bộ:

```text
main.py
   │
   ├── config
   ├── chat_bot
   │      │
   │      ├── embedding
   │      ├── FAISS
   │      ├── retriever
   │      ├── prompts
   │      └── Power Automate
   │
   └── UI/API
```

Dependency thực tế phải được xác định bằng source code chứ không được đoán.

---

# 21. Kiểm tra trước và sau refactor

Phải kiểm tra behavior trước khi thay đổi.

## Baseline

Chạy project hiện tại và ghi nhận:

- application startup;
- API endpoint;
- ChatBot response;
- RAG retrieval;
- embedding model;
- Vector DB;
- Power Automate;
- UI.

Sau refactor phải chạy lại cùng các test.

---

# 22. Smoke test bắt buộc

### Test 1 — Startup

Application phải start thành công.

### Test 2 — Health

Nếu project có:

```text
/health
```

phải tiếp tục hoạt động.

### Test 3 — Chat API

Nếu có:

```text
/ask
```

phải tiếp tục hoạt động.

### Test 4 — RAG

Test:

```text
Tội phạm là gì?
```

Phải tiếp tục chạy:

```text
Query
 ↓
Prompt processing
 ↓
Multi-query
 ↓
Retriever
 ↓
FAISS
 ↓
Context
 ↓
LLM
 ↓
Response
```

### Test 5 — Multi-turn

Ví dụ:

```text
Tội trộm cắp tài sản là gì?
```

sau đó:

```text
Mức phạt là bao nhiêu?
```

Phải giữ được conversational context.

### Test 6 — Power Automate

Kiểm tra request/response với Flow hiện tại.

### Test 7 — UI

UI phải truy cập được API và hiển thị response.

---

# 23. Không thay đổi công nghệ

Task này chỉ là:

> **Refactor / cleanup / reorganize project.**

Không tự ý:

- đổi framework;
- đổi LLM;
- đổi Embedding Model;
- đổi FAISS;
- đổi Power Automate;
- đổi API contract;
- đổi prompt behavior;
- đổi RAG architecture.

Nếu thấy một phần code có thể tối ưu, chỉ tối ưu implementation khi behavior vẫn tương đương.

---

# 24. Quy trình thực hiện

Thực hiện theo thứ tự:

```text
STEP 1
Đọc toàn bộ project
        ↓
STEP 2
Lập dependency map
        ↓
STEP 3
Xác định runtime files
        ↓
STEP 4
Xác định files có thể xóa
        ↓
STEP 5
Tạo cấu trúc thư mục mới
        ↓
STEP 6
Di chuyển source code
        ↓
STEP 7
Cập nhật imports
        ↓
STEP 8
Cập nhật paths
        ↓
STEP 9
Cập nhật README
        ↓
STEP 10
Cập nhật requirements
        ↓
STEP 11
Xóa cache/file không cần thiết
        ↓
STEP 12
Chạy application
        ↓
STEP 13
Smoke test
        ↓
STEP 14
Kiểm tra RAG
        ↓
STEP 15
Kiểm tra Power Automate
        ↓
STEP 16
Kiểm tra UI
```

---

# 25. Báo cáo sau khi thực hiện

Sau khi hoàn thành, cần báo cáo rõ:

## Files đã di chuyển

Ví dụ:

```text
config.py
→ app/core/config.py
```

## Files đã xóa

Ví dụ:

```text
__pycache__/
*.pyc
```

Và giải thích ngắn gọn lý do.

## Files được giữ nguyên

Liệt kê các file quan trọng.

## Logic đã kiểm tra

Ví dụ:

```text
✓ HuggingFace Embedding
✓ FAISS
✓ Retriever
✓ Multi-query
✓ Conversational context
✓ Power Automate
✓ FastAPI
✓ UI
```

## Test result

Ví dụ:

```text
✓ Application startup
✓ /health
✓ /ask
✓ RAG query
✓ Multi-turn conversation
✓ Power Automate request
✓ UI
```

---

# 26. Tiêu chí hoàn thành

Task chỉ được xem là hoàn thành khi:

- [ ] Project có cấu trúc thư mục rõ ràng.
- [ ] Không còn file cache không cần thiết.
- [ ] Không còn `.pyc`/`__pycache__` không cần thiết.
- [ ] Không xóa nhầm source code.
- [ ] Không xóa nhầm PDF/Knowledge Base.
- [ ] FAISS Vector DB vẫn hoạt động.
- [ ] HuggingFace Embedding vẫn hoạt động.
- [ ] Retriever vẫn hoạt động.
- [ ] Multi-query vẫn hoạt động.
- [ ] Conversational context vẫn hoạt động.
- [ ] Power Automate Flow vẫn hoạt động.
- [ ] API contract không bị thay đổi ngoài phạm vi cần thiết.
- [ ] UI vẫn hoạt động.
- [ ] Không có import lỗi.
- [ ] Không có path lỗi.
- [ ] `.env` vẫn được đọc đúng.
- [ ] Secret không bị expose.
- [ ] README được cập nhật.
- [ ] `requirements.txt` phù hợp.
- [ ] Smoke test thành công.

---

# 27. Nguyên tắc cuối cùng

**Không tối ưu bằng cách phá behavior.**

Nếu phải lựa chọn giữa:

```text
Cấu trúc đẹp hơn
```

và

```text
Logic hiện tại hoạt động ổn định
```

thì ưu tiên:

> **Logic hiện tại hoạt động ổn định.**

Mục tiêu của task là:

> **Clean project + rõ cấu trúc + loại bỏ file thừa + giữ nguyên toàn bộ logic và flow hiện tại.**
