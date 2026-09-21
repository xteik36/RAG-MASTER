# Content Filter cho RAG Chatbot

## 1. Mục tiêu

Chatbot hiện tại đã có **Topic Filter** để kiểm tra câu hỏi có thuộc chủ đề mà chatbot hỗ trợ hay không.

Tài liệu này bổ sung **Content Filter / Grounding Filter** để kiểm tra:

> Câu hỏi có thực sự được hỗ trợ bởi nội dung trong các tài liệu Knowledge Base đã truy xuất hay không?

Mục tiêu là ngăn LLM sử dụng kiến thức tổng quát bên ngoài tài liệu để trả lời các câu hỏi không có trong Knowledge Base.

---

## 2. Luồng xử lý đề xuất

```text
User Query
    │
    ▼
┌─────────────────┐
│   Topic Filter  │
└────────┬────────┘
         │
         ├── NO ──► Reject
         │
         ▼
    Retriever / RAG
         │
         ▼
┌──────────────────────┐
│ Content / Grounding  │
│       Filter         │
└──────────┬───────────┘
           │
           ├── NO ──► Reject
           │
           ▼
      Generate Answer
```

### Ý nghĩa

- **Topic Filter**: Câu hỏi có đúng phạm vi/chủ đề chatbot hỗ trợ không?
- **Retriever**: Tìm các đoạn tài liệu liên quan.
- **Content Filter**: Các đoạn tài liệu tìm được có chứa đủ thông tin để trả lời câu hỏi không?
- **Answer Generator**: Chỉ được trả lời khi Content Filter xác nhận `YES`.

---

## 3. Prompt cho Content Filter

Sử dụng prompt sau cho bước Content Filter:

```text
Bạn là bộ lọc kiểm tra xem câu hỏi của người dùng có được
hỗ trợ bởi các tài liệu được cung cấp hay không.

NHIỆM VỤ:
Xác định xem DOCUMENTS có chứa thông tin cần thiết để trả lời
trực tiếp QUESTION hay không.

QUY TẮC BẮT BUỘC:
1. Chỉ được đánh giá dựa trên DOCUMENTS.
2. Không sử dụng kiến thức bên ngoài DOCUMENTS.
3. Không suy luận, phỏng đoán hoặc bổ sung thông tin còn thiếu.
4. Câu hỏi cùng chủ đề với DOCUMENTS nhưng nội dung không được
   đề cập hoặc không đủ thông tin để trả lời → NO.
5. DOCUMENTS phải có thông tin trực tiếp liên quan đến yêu cầu
   của QUESTION → YES.
6. Nếu chỉ tìm thấy một vài từ khóa giống nhau nhưng không có
   thông tin trả lời câu hỏi → NO.
7. Không đánh giá dựa trên việc câu hỏi có vẻ hợp lý hay không.
8. Không tự trả lời QUESTION. Chỉ xác định DOCUMENTS có hỗ trợ
   QUESTION hay không.

QUESTION:
{query}

DOCUMENTS:
{context}

CHỈ ĐƯỢC TRẢ VỀ MỘT GIÁ TRỊ:
YES
hoặc
NO
```

---

## 4. Prompt cho Answer Generator

Sau khi Content Filter trả về `YES`, mới chuyển sang bước tạo câu trả lời.

Prompt:

```text
Bạn chỉ được trả lời QUESTION dựa trên thông tin có trong DOCUMENTS.

QUY TẮC BẮT BUỘC:
1. Chỉ sử dụng thông tin từ DOCUMENTS.
2. Không sử dụng kiến thức bên ngoài DOCUMENTS.
3. Không tự bổ sung thông tin không có trong DOCUMENTS.
4. Không suy luận để tạo ra quy định, điều kiện, mức phạt hoặc
   thông tin khác mà DOCUMENTS không cung cấp.
5. Nếu DOCUMENTS không đủ thông tin để trả lời QUESTION, hãy trả lời:

"Thông tin này không được đề cập trong các tài liệu được cung cấp."

QUESTION:
{query}

DOCUMENTS:
{context}
```

---

## 5. Logic xử lý

Pseudo-code:

```python
query = user_query

# Bước 1: kiểm tra chủ đề
topic_result = topic_filter(query)

if topic_result == "NO":
    return "Câu hỏi này không thuộc phạm vi thông tin được hỗ trợ."

# Bước 2: truy xuất tài liệu
documents = retriever(query)

# Bước 3: kiểm tra nội dung
content_result = content_filter(
    query=query,
    context=documents
)

if content_result == "NO":
    return "Thông tin này không được đề cập trong các tài liệu được cung cấp."

# Bước 4: tạo câu trả lời
answer = answer_generator(
    query=query,
    context=documents
)

return answer
```

---

## 6. Ví dụ kiểm thử

### Trường hợp 1 — Có trong tài liệu

**Question:**

```text
Những hành vi nào bị nghiêm cấm theo Pháp lệnh phòng, chống mại dâm?
```

Nếu tài liệu truy xuất chứa nội dung về các hành vi bị nghiêm cấm:

```text
Content Filter → YES
```

Sau đó mới tạo câu trả lời.

---

### Trường hợp 2 — Đúng chủ đề nhưng không có nội dung

**Question:**

```text
Thủ tục đăng ký kết hôn gồm những bước nào?
```

Nếu Topic Filter xác định đây vẫn là câu hỏi pháp luật:

```text
Topic Filter → YES
```

Nhưng 3 tài liệu không chứa quy định về đăng ký kết hôn:

```text
Content Filter → NO
```

Kết quả:

```text
Thông tin này không được đề cập trong các tài liệu được cung cấp.
```

LLM **không được tự sử dụng kiến thức pháp luật bên ngoài** để trả lời.

---

### Trường hợp 3 — Ngoài chủ đề

**Question:**

```text
Công thức tính diện tích hình tròn là gì?
```

```text
Topic Filter → NO
```

Không cần chạy Answer Generator.

---

## 7. Điểm quan trọng khi triển khai

### Không nên chỉ dựa vào Topic Filter

Topic Filter chỉ trả lời:

```text
"Câu hỏi này có thuộc chủ đề không?"
```

Nó không trả lời:

```text
"Tài liệu của tôi có câu trả lời cho câu hỏi này không?"
```

Do đó cần hai lớp kiểm tra:

```text
Topic Filter
     +
Content / Grounding Filter
```

---

## 8. Không để LLM tự trả lời khi Content Filter = NO

Sai:

```text
Retriever
   ↓
LLM
   ↓
LLM tự quyết định có trả lời hay không
```

Đúng:

```text
Retriever
   ↓
Content Filter
   │
   ├── NO  → Reject
   │
   └── YES
        ↓
       LLM
```

Điều này giúp giảm trường hợp LLM dùng kiến thức pretrained để trả lời câu hỏi không có trong Knowledge Base.

---

## 9. Khuyến nghị thêm

Nếu Retriever trả về similarity score, có thể kết hợp:

```text
Similarity Threshold
        +
Content Filter
        +
Answer Generator
```

Ví dụ:

```python
documents = retriever(query)

if not documents:
    return "Thông tin này không được đề cập trong các tài liệu được cung cấp."

content_result = content_filter(
    query=query,
    context=documents
)

if content_result != "YES":
    return "Thông tin này không được đề cập trong các tài liệu được cung cấp."

return answer_generator(query, documents)
```

Không nên chỉ dùng similarity score để kết luận tài liệu có câu trả lời. Một tài liệu có thể có từ khóa tương tự nhưng không thực sự chứa thông tin cần thiết.

---

## 10. Mục tiêu cuối cùng

Chatbot cần tuân thủ nguyên tắc:

```text
ĐÚNG CHỦ ĐỀ
      AND
CÓ THÔNG TIN TRONG KNOWLEDGE BASE
      ↓
    ANSWER
```

Nếu thiếu một trong hai điều kiện:

```text
      ↓
    REJECT
```

Như vậy chatbot sẽ không chỉ được lọc theo **chủ đề**, mà còn được lọc theo **nội dung thực tế có trong Knowledge Base**.
