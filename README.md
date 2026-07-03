# JMDownloader

JMDownloader 是一个跨平台桌面应用，用 Flutter 提供界面，并通过本地 Python worker 调用 `jmcomic`。

## 已实现

- **启动与健康检查**：应用启动时拉起本地 worker，读取其启动信息（端口/base_url），并轮询 `/health` 确认就绪。worker 通过监视 stdin 与应用生命周期绑定，应用退出/崩溃时自动结束，不残留孤儿进程。
- **搜索为主入口**：支持按综合/作品名/作者/标签筛选；输入纯 JM 号直接进入详情页，关键词则进入搜索结果页，结果支持翻页。
- **本子详情**：点击搜索结果（或提交 JM 号）请求 `/albums/{albumId}`，渲染本子详情和章节列表。
- **下载链路**：选择「下载全部」或勾选章节「下载选中」，worker 在后台线程调用 `jmcomic` 下载，前端按秒轮询进度。
  - **取消**：进行中或排队中的任务都可即时取消。运行中的任务在下一张图片/章节边界停止；仅在队列中等待的任务会立即出队收尾，不必等到有槽位释放。
  - **重试/续传**：失败或已取消的任务可重试，复用同一任务 id 原地续传。`jmcomic` 会跳过已下载的图片，进度会把这些已存在的图片一并计入，因此续传时进度条不会停在「本次新下载数」而能正确到达 100%。
  - **重新下载**：历史里已完成的任务可「重新下载」，以原本的格式/章节范围重新入队。
- **历史管理**：删除单条已结束的记录，或一键清空全部已结束记录（进行中的任务不受影响，已下载的文件不会被删除）。可从历史项打开下载目录。
- **登录与收藏**：在「Favorites」页登录禁漫账号后，可分页浏览账号收藏的本子（支持切换收藏夹），点击直接进入详情页下载。登录通过 jmcomic 内置的 login 插件完成；worker 只持久化用户名和登录 cookies（不保存密码），重启后自动恢复会话，cookies 失效时收藏请求会报错并引导重新登录。
- **设置**：自定义下载目录（可浏览选择）、默认输出格式、打包方式（分章节/合并）、图片格式、同时最大下载数、下载速度（单任务并发图片数）。设置持久化到本地 worker，重启后依然生效。

## Worker HTTP 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |
| GET | `/search?query=&page=&type=` | 搜索；`type` 取 `site`/`work`/`author`/`tag`（默认 `site`），`page` 默认 1 |
| GET | `/albums/{id}` | 本子详情（含章节列表） |
| POST | `/downloads` | 创建下载任务，body `{album_id, photo_ids?, output?, merge?}`；`photo_ids` 为空表示下载全本，`output` 省略时取 `images`，`merge` 省略时取设置中的默认打包方式 |
| GET | `/downloads` | 列出全部任务（含历史，按创建时间倒序） |
| GET | `/downloads/{taskId}` | 查询任务进度（status/downloaded/total/error 等） |
| POST | `/downloads/{taskId}/cancel` | 取消任务（运行中或排队中均可） |
| POST | `/downloads/{taskId}/retry` | 重试失败/已取消的任务（原地续传） |
| DELETE | `/downloads/{taskId}` | 删除单条记录；仅允许删除已结束（completed/failed/cancelled）的任务，进行中的需先取消 |
| DELETE | `/downloads` | 清空所有已结束的任务，返回被删除的 id 列表；进行中的任务保持不动 |
| GET | `/auth/status` | 登录状态，返回 `{logged_in, username}` |
| POST | `/auth/login` | 登录，body `{username, password}`；失败返回 401，成功后会话持久化（仅 cookies，不存密码） |
| POST | `/auth/logout` | 退出登录并清除持久化会话 |
| GET | `/favorites?page=&folder_id=` | 收藏列表（需登录）；`page` 默认 1，`folder_id` 默认 `0`（全部），返回收藏夹列表与当页本子 |
| GET | `/settings` | 读取设置 |
| PUT | `/settings` | 更新设置，键：`download_dir`/`default_output_format`/`image_format`/`max_concurrent_downloads`/`image_threads`/`default_merge`。整份请求体先校验再统一应用，任一字段非法（如空目录、非法格式）则整体拒绝，不会出现部分字段已保存、部分失败的情况 |

任务状态为 `queued`/`running`/`completed`/`failed`/`cancelled`。后三者为终态。

下载目录由环境变量 `JM_DOWNLOAD_DIR` 指定，默认用户 Downloads 下的应用目录；也可在设置页持久化覆盖。worker 数据库（任务/设置）默认写入平台标准的应用数据目录，可用 `JM_DATA_DIR` 覆盖。

并发设置：`max_concurrent_downloads`（同时进行的任务数，1–10，默认 3）与 `image_threads`（单任务并发图片数，1–50，默认 30）。超出并发上限的任务保持 `queued`，待有空闲槽位再启动。

图片格式：`image_format` 取 `png`/`jpg`/`webp`，默认 `png`。禁漫原图为 webp，worker 通过 jmcomic 的 `download.image.suffix` 转码；选 `webp` 则保留原图、不转码。

打包方式：`default_merge`（bool，默认 `false`）仅对 PDF/ZIP 生效。`false` 为每章一个文件，`true` 为整本合成单个文件；创建任务时可用 body 的 `merge` 临时覆盖默认值。设置中会做 clamp/归一化：并发与线程数超范围会被夹到边界，未知图片格式回退为默认值。

## 开源与第三方声明

本项目使用第三方开源库 [`JMComic-Crawler-Python`](https://github.com/hect0x7/JMComic-Crawler-Python)（Python 包名：`jmcomic`）作为本地 worker 的核心 JM API 与下载能力来源。该项目基于 MIT License 开源。

按照 MIT License 要求，本仓库保留其版权声明与许可协议文本；详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

本项目与 `JMComic-Crawler-Python` 上游仓库保持分离。除依赖调用外，如后续复制或修改上游源码，应在对应文件或第三方声明中继续保留原版权声明和 MIT License 文本。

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
