---
title: "GitHub - suraj-86/ast-fingerprint: An Algorithmic Source Code Plagiarism Detection System using Abstract Syntax Trees, Depth-First Traversal, and N-Gram Hashing."
type: source
created: "2026-07-30T06:30:22.504373"
source: "https://github.com/suraj-86/ast-fingerprint"
word_count: 686
tags: [research-source, web]
anchor_id: "d44768c59"
---
An Algorithmic Source Code Plagiarism Detection System using Abstract Syntax Trees, Depth-First Traversal, and N-Gram Hashing.

## 📖 Project Vision

[](https://github.com/suraj-86/ast-fingerprint#-project-vision)
With the increasing scale of computer science education, traditional text-based plagiarism detectors (Type-1 clones) are easily circumvented by basic variable renaming or formatting changes. **AST-Fingerprint** evaluates the foundational logical structure of source code rather than its cosmetic syntax. By analyzing the "skeletal" control flow using Abstract Syntax Trees (ASTs), this system provides a mathematically verifiable metric of structural similarity to detect Type-2 and Type-3 code clones.

* * *

## 🚀 Version 2.0 Features

[](https://github.com/suraj-86/ast-fingerprint#-version-20-features)
*   **Structural Analysis:** Ignores variable renaming, whitespace, formatting, and comments mathematically.
*   **Multi-Language Engine Support:** Seamlessly analyzes code structures across JavaScript, TypeScript, Python, CSS, C, C++, and Java.
*   **Interactive Side-by-Side Code Diff Viewer:** Powered by Microsoft's Monaco Editor (`@monaco-editor/react`), allowing auditors to inspect structural line-by-line code matches visually.
*   **Downloadable Official PDF Audit Reports:** Generates professional in-memory PDF summary reports containing similarity scores, N-gram metrics, and file metadata for academic records.
*   **Strict Input Validation:** Cross-references file extensions with selected parser engines to prevent runtime parsing faults.
*   **Tamper-Resistant N-Gram Hashing:** Utilizes sliding windows over DFS node traversals to detect gapped clones and code reordering.
*   **In-Memory Processing:** Leverages Express and Multer to process files entirely in RAM, eliminating disk I/O bottlenecks.
*   **Modern SaaS Dashboard:** High-end glassmorphism UI built with React.js and Vite.

* * *

## 🛠️ Technology Stack

[](https://github.com/suraj-86/ast-fingerprint#%EF%B8%8F-technology-stack)
| Component | Technology | Purpose |
| --- | --- | --- |
| **Frontend UI** | React.js (v18), Vite, CSS3 | Single Page Application (SPA) architecture for asynchronous file handling and dynamic feedback. |
| **API Backend** | Node.js (v20 LTS), Express.js | Non-blocking backend using ES Modules to handle HTTP POST multipart requests. |
| **Parser Engine** | Tree-sitter | High-performance, incremental parsing framework for concrete and abstract syntax tree generation. |
| **Deployment** | Vercel & Render | Cloud infrastructure hosting the frontend client and backend microservice. |

## 📦 Project Structure

[](https://github.com/suraj-86/ast-fingerprint#-project-structure)

```
ast-fingerprint/
│
├── backend/                  # Express API server
│   ├── index.js              # Main application entry, parser mapping, and Jaccard logic
│   ├── package.json          # Backend dependencies & scripts
│   └── .npmrc                # Dependency resolution configurations
│
├── client/                   # React.js Frontend (Vite)
│   ├── public/               # Static assets
│   ├── src/                  # React components and styling
│   │   ├── App.jsx           # Main dashboard workspace logic
│   │   ├── App.css           # Modern glassmorphism styling
│   │   └── main.jsx          # React DOM entry point
│   ├── index.html            # HTML document template
│   └── package.json          # Frontend dependencies
│
├── .gitignore                # Git exclusion rules
└── README.md                 # Project documentation
```

## AST Fingerprint & Code Plagiarism Detection System

[](https://github.com/suraj-86/ast-fingerprint#ast-fingerprint--code-plagiarism-detection-system)
> **Academic Minor Project — 2026**
> 
> **Developed by:** Suraj
> 
> **GitHub Repository:**[github.com/suraj-86/ast-fingerprint](https://github.com/suraj-86/ast-fingerprint)

* * *

## 🌐 Live Demo & Deployment

[](https://github.com/suraj-86/ast-fingerprint#-live-demo--deployment)
*   **Frontend Client:**[https://ast-fingerprint.vercel.app](https://ast-fingerprint.vercel.app/)
*   **Backend API Service:** on RENDER

* * *

## ⚙️ How to Run Locally

[](https://github.com/suraj-86/ast-fingerprint#%EF%B8%8F-how-to-run-locally)
### Prerequisites

[](https://github.com/suraj-86/ast-fingerprint#prerequisites)
*   **Node.js:** v18 or v20 LTS recommended
*   **npm:** Node Package Manager

### Installation & Setup

[](https://github.com/suraj-86/ast-fingerprint#installation--setup)
1.   **Clone the repository:**

git clone https://github.com/suraj-86/ast-fingerprint.git
cd ast-fingerprint 
2.   **Setup and Start the Backend:**

cd backend
npm install --legacy-peer-deps
node index.js 
_The API server will start on `http://localhost:5000`_

3.   **Setup and Start the Frontend:**_(Open a separate terminal window and run)_

cd client
npm install
npm run dev 
_The Vite development server will start on `http://localhost:5173`_

* * *

## 🧠 Algorithmic Pipeline

[](https://github.com/suraj-86/ast-fingerprint#-algorithmic-pipeline)
1.   **Lexical Parsing:** Ingested source code strings are parsed by Tree-sitter language bindings into hierarchical syntax trees.
2.   **Depth-First Search (DFS) Traversal:** Recursive traversal extracts structural node types (`IfStatement`, `BinaryExpression`, etc.) while stripping away user-defined variable names and literals.
3.   **N-Gram Sliding Window:** The linear sequence of node types is partitioned into overlapping $n$-grams to capture localized syntax patterns.
4.   **Jaccard Similarity Calculation:** The intersection over union of the source and suspect N-gram sets is computed to generate a final deterministic similarity percentage score.

* * *

## 📄 License & Author

[](https://github.com/suraj-86/ast-fingerprint#-license--author)
*   **Author:** Suraj
*   **Project Type:** Academic Minor Project — 2026