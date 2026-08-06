# 打包 Worker 中文路径 SSL 启动修复设计

## 背景

Windows 版 `jm_worker.exe` 从纯 ASCII 路径启动正常，但可执行文件位于含中文字符的目录时，会在导入 `curl_cffi` 的过程中调用 `ssl.get_default_verify_paths()`，并因路径字节被按 UTF-8 解码而抛出 `UnicodeDecodeError`。崩溃发生在 worker 输出 `worker-started` 之前，因此桌面应用无法使用任何依赖 worker 的功能。

已验证：在首次导入 `curl_cffi` 前，将 `SSL_CERT_FILE` 指向冻结包内的 `_internal/certifi/cacert.pem`，同一二进制可从中文路径正常启动。

## 目标

- 打包后的 Windows worker 可从含中文字符的安装目录启动。
- 用户已设置且指向有效文件的 `SSL_CERT_FILE` 必须原样保留。
- `SSL_CERT_FILE` 缺失或指向不存在的文件时，自动改用冻结包内的 certifi CA 文件。
- ASCII 路径、开发环境启动方式和现有 worker 行为不得回归。
- 打包流程必须自动验证中文路径启动场景，防止问题再次出现。

## 非目标

- 不更改 `jmcomic`、`curl_cffi` 或 CPython 的实现。
- 不由 Flutter 启动器管理 Python CA 路径。
- 不改变下载、登录或 API 行为。

## 设计

### PyInstaller runtime hook

新增一个仅用于冻结构建的 runtime hook，并在 `jm_worker.spec` 的 `Analysis.runtime_hooks` 中注册。PyInstaller 会在应用入口及其依赖导入前执行该 hook，因此它不依赖当前或未来的 Python 模块导入顺序。

hook 按以下顺序处理：

1. 读取 `SSL_CERT_FILE`。
2. 若其非空且指向现有文件，保持不变并结束。
3. 若其缺失或无效，使用 `sys._MEIPASS/certifi/cacert.pem` 作为随包 CA 候选路径。
4. 候选文件存在时，将其绝对路径写入 `SSL_CERT_FILE`。
5. 候选文件缺失时抛出包含预期路径的明确启动错误，避免继续进入难以诊断的深层导入异常。

`jm_worker.spec` 将显式收集 certifi 数据文件，使 runtime hook 所依赖的 CA 文件成为打包契约，而不是依赖其他包的间接收集行为。

### 数据流

```text
PyInstaller bootloader
  -> runtime hook
     -> 有效用户 SSL_CERT_FILE：保留
     -> 缺失/无效：使用随包 certifi CA
  -> jm_worker 入口
  -> jmcomic / curl_cffi 导入
  -> worker-started
```

### 错误处理

- 有效的用户 CA 文件具有最高优先级。
- 无效的用户值不会阻止随包回退。
- 随包 CA 缺失代表构建产物不完整，启动时给出明确错误并失败。
- runtime hook 不打印成功日志，避免污染 Flutter 期望的首行 JSON 协议。

## 测试

### 自动化单元测试

为 runtime hook 覆盖四种行为：

- 保留有效的用户 `SSL_CERT_FILE`。
- 将缺失的变量设置为随包 CA。
- 将指向不存在文件的变量替换为随包 CA。
- 随包 CA 缺失时产生明确错误。

测试使用临时目录模拟 `sys._MEIPASS`，不依赖真实 PyInstaller 构建。

### 打包冒烟测试

新增可重复运行的 Windows 打包冒烟检查：

1. 将完整 `dist/jm_worker` 复制到临时中文目录。
2. 用独立临时数据目录启动复制后的 `jm_worker.exe`。
3. 验证首行是合法的 `worker-started` JSON。
4. 关闭 stdin，验证 worker 能正常退出。
5. 清理临时文件。

打包脚本在冻结 worker 后、构建 Flutter 前执行该检查；失败即终止打包。

### 完整验证

- 运行 worker 全部 pytest 测试。
- 运行 Flutter 测试。
- 执行 Windows 完整打包。
- 分别验证 ASCII 路径与中文路径下的冻结 worker 启动。

## 成功标准

- 中文路径下不再出现 `ssl.get_default_verify_paths()` 的 `UnicodeDecodeError`。
- 有效用户 CA 配置不被覆盖。
- 打包冒烟检查和现有测试全部通过。
- 最终仓库只包含本修复相关代码、测试和文档改动。
