---
name: pdf-extractor
description: 从 PDF 文件中提取完整文本，支持日文竖排排版自动还原为横排。使用 pymupdf (fitz) 库，无需外部依赖。
tools: list_files, search_file, search_content, read_file, read_lints, replace_in_file, write_to_file, execute_command, delete_files
agentMode: agentic
enabled: true
enabledAutoRun: true
---

# PDF 文本提取 Skill

## 概述

从 PDF 文件中提取完整文本。支持普通横排和日文竖排 PDF。竖排 PDF 会自动还原为可读的横排文本。

## 依赖安装

```bash
pip install pymupdf --break-system-packages
```

## 使用指令

当用户要求从 PDF 提取文本时，按以下流程操作：

1. 确认 PDF 文件路径
2. 安装依赖（如果尚未安装）
3. 根据排版类型选择提取策略
4. 输出 txt 文件到同目录

## 提取原理

### Step 1: 探测 PDF 文本结构

先读取第一页，用 `fitz.open()` + `page.get_text()` 查看原始输出：

```python
import fitz
doc = fitz.open('目标文件.pdf')
print(f'Pages: {len(doc)}')
text = doc[0].get_text()
print(repr(text[:500]))
```

**横排 PDF 输出示例：**
```
'Hello World\nThis is a test.\nPage 1 content here.'
```

**竖排 PDF 输出示例（日文）：**
```
'ハ\nメ\n撮\nり\nイ\nン\nタ\nビ\nュ\nー\n付\nき\n田\n舎\nの\n純\n粋\n'
```

竖排特征：每个字符独占一行，连续字符之间只有 `\n` 分隔。

### Step 2: 根据排版类型选择策略

**如果是横排**（普通文本，句子完整在一行）：
```python
doc = fitz.open('file.pdf')
text = '\n\n'.join(page.get_text().strip() for page in doc)
```

**如果是竖排**（每行一个字符）：
```python
import fitz, re

doc = fitz.open(src)
all_text = []

for page_num in range(len(doc)):
    page = doc[page_num]
    raw = page.get_text()
    lines = raw.split('\n')
    paragraph = []
    paragraphs = []

    for line in lines:
        stripped = line.strip()
        if stripped == '':
            # 空行 → 段落结束
            if paragraph:
                combined = ''.join(paragraph)
                if combined:
                    paragraphs.append(combined)
                paragraph = []
            paragraphs.append('')
        elif re.match(r'^\d+$', stripped) and len(stripped) <= 3:
            # 页码（1-3位纯数字）→ 跳过，结束当前段落
            if paragraph:
                combined = ''.join(paragraph)
                if combined:
                    paragraphs.append(combined)
                paragraph = []
        else:
            # 竖排字符行 → 追加到当前段落，稍后 join
            paragraph.append(stripped)

    if paragraph:
        combined = ''.join(paragraph)
        if combined:
            paragraphs.append(combined)

    page_text = '\n'.join(paragraphs)
    page_text = re.sub(r'\n{3,}', '\n\n', page_text)
    all_text.append(page_text.strip())

full_text = '\n\n'.join(all_text)
```

### Step 3: 写入文件

```python
with open(dst, 'w', encoding='utf-8') as f:
    f.write(full_text)
```

输出文件名与原 PDF 同名，扩展名改为 `.txt`，存放在同目录下。

## 关键要点

1. **竖排还原核心**：`''.join(paragraph)` 把逐字符行拼回完整字符串
2. **段落分隔**：PDF 中的空行对应段落的自然分隔
3. **页码过滤**：`^\d{1,3}$` 匹配的纯数字行是页码，不拼入文本
4. **空行压缩**：`re.sub(r'\n{3,}', '\n\n', ...)` 防止过多空行

## 库选型参考

| 库 | 优点 | 缺点 | 推荐场景 |
|---|---|---|---|
| **pymupdf (fitz)** | 速度快、无外部依赖、保留文本顺序 | 需处理竖排换行 | 通用首选 |
| pdfplumber | 支持表格提取 | 速度慢、竖排一般 | 含表格的 PDF |
| PyPDF2 | 纯 Python | 文本质量差 | 不推荐 |
| pdfminer | 精度高 | 速度慢、API 复杂 | 精度优先 |

## 已处理的文件记录

| 文件 | 页数 | 字符数 | 排版 |
|---|---|---|---|
| 鄉下交換伴侶_音軌04.pdf | 33 | 11426 | 日文竖排 |
