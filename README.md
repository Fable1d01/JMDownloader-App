# JMDownloader

JMDownloader 是一个跨平台桌面应用，用 Flutter 提供界面，并通过本地 Python worker 调用 `jmcomic`。

## 已实现

- 启动本地 worker 并检查 `/health`。
- 搜索为主入口：支持按综合/作品名/作者/标签筛选；输入纯 JM 号直接进入详情页，关键词则进入搜索结果页。
- 点击搜索结果（或提交 JM 号）请求 `/albums/{albumId}`，渲染本子详情和章节列表。
- 下载链路：选择「下载全部」或勾选章节「下载选中」，worker 在后台线程调用 `jmcomic` 下载，前端轮询进度，可取消。
- 设置：自定义下载目录（可浏览选择）、默认输出格式、打包方式（分章节/合并）、图片格式、同时最大下载数、下载速度（单任务并发图片数）。

## Worker HTTP 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |
| GET | `/search?query=&page=&type=` | 搜索；`type` 取 `site`/`work`/`author`/`tag`（默认 `site`） |
| GET | `/albums/{id}` | 本子详情（含章节列表） |
| POST | `/downloads` | 创建下载任务，body `{album_id, photo_ids?, output?, merge?}`；`photo_ids` 为空表示下载全本，`merge` 省略时取设置中的默认打包方式 |
| GET | `/downloads` | 列出全部任务 |
| GET | `/downloads/{taskId}` | 查询任务进度（status/downloaded/total/error） |
| POST | `/downloads/{taskId}/cancel` | 取消任务 |
| POST | `/downloads/{taskId}/retry` | 重试失败/已取消的任务 |
| GET | `/settings` | 读取设置 |
| PUT | `/settings` | 更新设置，键：`download_dir`/`default_output_format`/`image_format`/`max_concurrent_downloads`/`image_threads`/`default_merge` |

下载目录由环境变量 `JM_DOWNLOAD_DIR` 指定，默认 `./downloads`；也可在设置页持久化覆盖。
并发设置：`max_concurrent_downloads`（同时进行的任务数，1–10）与 `image_threads`（单任务并发图片数，1–50）。
图片格式：`image_format` 取 `png`/`jpg`/`webp`，默认 `png`。禁漫原图为 webp，worker 通过 jmcomic 的 `download.image.suffix` 转码；选 `webp` 则保留原图、不转码。
打包方式：`default_merge`（bool，默认 `false`）仅对 PDF/ZIP 生效。`false` 为每章一个文件，`true` 为整本合成单个文件；创建任务时可用 body 的 `merge` 临时覆盖默认值。

## 本地开发运行

```bash
# worker 单测（依赖已装进 .venv，无需外部 jmcomic 源码路径）
cd services/jm_worker
PYTHONPATH=src .venv/Scripts/python -m pytest

# flutter 校验
cd apps/flutter_desktop
flutter analyze && flutter test
```

应用代码与 `JMComic-Crawler-Python` 上游仓库保持分离。开发时通过本地 path dependency 使用上游源码，发布时再固定依赖版本并打包 worker。

## Worker 启动与打包

`WorkerLaunchConfig.resolve()` 在运行时定位 worker，不含任何写死路径：

1. 优先使用打包产物：app 可执行文件同级目录下的 `worker/jm_worker(.exe)`（PyInstaller 冻结的独立程序，用户机器无需安装 Python）。
2. 回退到开发环境：从可执行文件目录与当前工作目录逐级向上查找 `services/jm_worker/.venv/<interpreter>`，命中后以 `-m jm_worker.main` 启动。
3. 两者都没有时抛出 `WorkerLaunchException`。

打包 Windows 便携版（在 worker venv 内、仓库根目录执行）：

```bash
bash scripts/package_windows.sh
```

脚本会用 PyInstaller 冻结 worker、构建 Flutter release，将冻结产物放到 app 同级的 `worker/` 子目录，最后打包成 `dist/JMDownloader-windows-<version>.zip`。
