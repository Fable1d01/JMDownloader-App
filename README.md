# JM Helper

JM Helper 是一个跨平台桌面应用，用 Flutter 提供界面，并通过本地 Python worker 调用 `jmcomic`。

## 已实现

- 启动本地 worker 并检查 `/health`。
- 输入 JM ID 请求 `/albums/{albumId}`，渲染本子详情和章节列表。
- 下载链路：选择「下载全部」或勾选章节「下载选中」，worker 在后台线程调用 `jmcomic` 下载，前端轮询进度，可取消。

## Worker HTTP 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |
| GET | `/albums/{id}` | 本子详情（含章节列表） |
| POST | `/downloads` | 创建下载任务，body `{album_id, photo_ids?}`；`photo_ids` 为空表示下载全本 |
| GET | `/downloads/{taskId}` | 查询任务进度（status/downloaded/total/error） |
| POST | `/downloads/{taskId}/cancel` | 取消任务 |

下载目录由环境变量 `JM_DOWNLOAD_DIR` 指定，默认 `./downloads`。

## 本地开发运行

```bash
# worker 单测
cd services/jm_worker
PYTHONPATH="src:/path/to/JMComic-Crawler-Python/src" python -m pytest

# flutter 校验
cd apps/flutter_desktop
flutter analyze && flutter test
```

应用代码与 `JMComic-Crawler-Python` 上游仓库保持分离。开发时通过本地 path dependency 使用上游源码，发布时再固定依赖版本并打包 worker。

> 注意：`apps/flutter_desktop/lib/main.dart` 目前用写死的绝对路径启动 worker（开发期 demo）。发布前需改为相对路径 / 打包好的 worker 可执行文件。
