# Windows 离线演示启动器

这里保存独立部署包的启动器源码。直接运行仓库请使用上一级的 `start.cmd`。离线部署需要提前备齐本地运行组件。

## 文件布局

- `一键启动.cmd` 与 `停止服务.cmd` 位于演示目录，和 `app` 同级。
- `app` 接收仓库根目录的应用源码、六个 CSV、`frontend`、已下载的 `models` 和本目录的启动器源文件。不要复制开发用 `.env`、数据库数据、密码或日志。
- `app/runtime/python/python.exe` 是带有项目依赖的独立 Python。图谱脚本使用 pyvis 附带的 vis-network，或从 `app/lib/vis-9.1.2` 加载。
- `app/runtime/jre/bin/java.exe` 使用 Java 21，`app/neo4j` 使用全新的 Neo4j Community 5.26.32 发行目录。保留认证，限制到回环地址。用 JDK 在 `app` 下运行 `javac -encoding UTF-8 -cp "neo4j/lib/*" CourseDatabase.java` 生成启动类。
- 可选千问功能需要 `app/tools/nodejs/node.exe`、`download_qwen.py` 生成的 `tools/qwen-runtime` 与对应权重。Live2D 按主文档在 `app` 内配置。第三方资源须遵守各自的使用与分发条款。

## 启动和退出

双击「一键启动.cmd」。启动器为本目录生成独立的数据库凭据，启动 Neo4j、导入 CSV、加载向量索引，在就绪后自动打开浏览器。默认端口为 8501、7688、7475，被占用时另选本机空闲端口。结束时双击「停止服务.cmd」。

启动器只读取本目录 `app/settings.env` 的可选 `LLM_API_KEY`，留空即可离线使用。首次运行产生的 `app/.local` 含本机连接信息，请勿将使用过的目录重新打包分享。

