# amadeus-curriculum-graphrag

**Amadeus · 计算机科学与技术（师范）课程知识图谱问答系统**

输入“操作系统的两跳先修课”，Amadeus 会列出两条路径，并为每一步标出课程关系的来源。连接 Neo4j 后，可以展开本次回答的关系图，也可以在「知识图谱」里搜索和筛选整个培养方案。

```text
C语言程序设计 ──→ 数据结构 ──→ 操作系统
离散数学 ───────→ 数据结构 ──→ 操作系统
```

## 快速启动

在 Windows x64 上安装 Python 3.11 或更高版本并加入 PATH。下载源码并解压，双击 **start.cmd**。初次运行需要联网安装依赖并下载约 24 MB 的 BGE 嵌入模型。看到启动提示后打开 [本机问答页面](http://127.0.0.1:8501/)，结束时按 Ctrl+C。项目在 Windows 和 Python 3.14.3 下测试。

也可以在项目目录打开 PowerShell 手动启动。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe download_model.py
.\.venv\Scripts\python.exe server.py
```

默认从六个 CSV 读取课程数据，配合 BGE 和 FAISS 在本机检索。无需配置 API 密钥。没有 Neo4j 时可以查询课程、对比学分和追溯先修路径。全图浏览与回答关系图需要连接数据库。

| 试着提问 | 核对结果 |
| --- | --- |
| 指标点 2-3 的高支撑课程有哪些？ | 7 门课程，各自附有支撑关系 |
| 离散数学支撑哪些毕业要求指标点？ | GA3.2 高支撑，GA3.4 低支撑 |
| 对比数据结构和操作系统的学分 | 两门课相差 2 学分 |
| 想加强数学、物理和自然科学基础，应该关注哪些课程支撑关系？ | 查看语义检索返回的课程与指标证据 |

## 连接 Neo4j

1. 启动专用于本实验的 Neo4j 实例，记录 Bolt 地址、用户名和密码。实验使用 Neo4j Community 5.26.32。
2. 首次配置时将 [.env.example](.env.example) 复制为 `.env`。填入 `NEO4J_URI`、`NEO4J_USER` 和 `NEO4J_PASSWORD`。示例端口是 7688，按实际监听端口修改。
3. 重启应用。启动时 [graph_import.py](graph_import.py) 会在默认数据库创建唯一约束，按标识符合并节点和关系，更新同标识符的属性。它会保留其他数据，因此请使用独立的空库。
4. 打开「知识库」检查连接，在「知识图谱」筛选关系。也可访问 [服务状态](http://127.0.0.1:8501/api/status) 查看 `ready`、`graph` 和 `vector`。

### 图数据模型

从空库导入本仓库的 CSV，得到 **118 个节点、338 条关系**。76 门课程中，有 66 门登记了开课学院。缺失记录按未知处理。

| 节点标签 | 数量 | 属性 |
| --- | ---: | --- |
| `College` | 9 | `id`、`name` |
| `Course` | 76 | `code`、`name`、`module`、`courseType`、`credits` |
| `Indicator` | 33 | `id`、`name`、`level`，包含一级毕业要求和二级指标点 |

| 方向 | 数量 | 含义 |
| --- | ---: | --- |
| `(College)-[:OFFERS]->(Course)` | 66 | 学院开设课程，学期保存在 offers.csv |
| `(Course)-[:SUPPORTS]->(Indicator)` | 240 | 支撑强度 `strength` 为高、中、低 |
| `(Indicator)-[:PART_OF]->(Indicator)` | 25 | 二级指标点归属于一级毕业要求 |
| `(Course)-[:PREREQUISITE_OF]->(Course)` | 7 | 箭头从先修课程指向后续课程 |

在 Neo4j Browser 中查看所有关系和孤立节点，可执行以下查询。

```cypher
MATCH (n)
WHERE n:College OR n:Course OR n:Indicator
OPTIONAL MATCH (n)-[r:OFFERS|SUPPORTS|PART_OF|PREREQUISITE_OF]->(m)
RETURN n, r, m
```

## 模型和界面

- **检索**　[rag_qa.py](rag_qa.py) 处理课程名、指标编号、支撑强度、对比与多跳问题。语义查询使用 BGE 中文 512 维向量，也可在 Windows x64 安装 Node.js 和 npm 后执行 `.\.venv\Scripts\python.exe download_qwen.py`，再从「偏好设置」切换到千问 Q8。该模型约 639 MB，生成 1024 维向量。首次切换需建立索引。
- **生成**　如需 DeepSeek 整理回答，在本机 `.env` 中配置 `LLM_API_KEY`、`LLM_MODEL` 和 `LLM_BASE_URL`，重启服务。启用后会向所选服务发送问题和相关课程证据。请勿提交密钥。
- **对比实验**　安装两个本地模型后执行 `.\.venv\Scripts\python.exe compare_embeddings.py`，可重新生成[检索对比结果](frontend/model-comparison.json)。实验以 12 道改写问题评估向量召回，结果仅反映这组样本。

### Live2D 学习搭档

前端保留了问答联动表情、动作、半身与全身切换。未配置形象时会自动使用简洁的问答界面。

1. 从原作者神宫凉子的发布页获取 **DeepSeek-chan（大肥鱼）** 免费配布模型，阅读原包的使用须知。将完整目录内容放到 `static/live2d/`，使该目录直接包含 `大肥鱼.model3.json`、`Exp3/`、`Animation/` 和原始贴图目录。
2. 在项目目录运行 `python prepare_live2d.py`。脚本会生成网页入口 `amadeus.model3.json`，保留原件。已有此入口时可以跳过。
3. 将 [PixiJS 6.5.10](https://unpkg.com/pixi.js@6.5.10/dist/browser/pixi.min.js)、按 [Live2D Cubism SDK](https://www.live2d.com/en/sdk/license/) 使用条款获取的 Cubism Core 及 [pixi-live2d-display 0.4.0](https://unpkg.com/pixi-live2d-display@0.4.0/dist/cubism4.min.js) 放入 `lib/live2d/`。对应文件名为 `pixi.min.js`、`live2dcubismcore.min.js`、`cubism4.min.js`。
4. 重启应用，使用支持 WebGL 的桌面浏览器打开页面。窄屏下会隐藏形象栏。

原画及拆分由 **神宫凉子** 完成，Live2D 建模由 **霓虹猫_NeonNeko** 完成。按原包使用须知，推荐模型时请分享原始发布页，保留作者署名，勿擅自重新分发完整模型。仓库仅提供接入代码。

## 验证与许可

```powershell
.\.venv\Scripts\python.exe -m unittest -q test_rag test_model_switch
.\.venv\Scripts\python.exe test_multihop.py
.\.venv\Scripts\python.exe test_compare.py
```

[portable](portable/) 保存 Windows 离线演示版的启动器源码。GitHub 源码包通过根目录的 `start.cmd` 运行，Python、Java、数据库、模型权重与 Live2D 资源需按所用功能另行准备。

项目代码采用 [MIT 许可证](LICENSE)。第三方组件、模型和课程资料各自保留原有权利。课程数据用于实验，选课或毕业审核请以正式培养方案为准。

