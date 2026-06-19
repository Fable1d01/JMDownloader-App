import 'dart:io';

import 'package:flutter/material.dart';

import '../album_detail/models.dart';
import 'download_controller.dart';

class HistoryPage extends StatelessWidget {
  const HistoryPage({super.key, required this.controller});

  final DownloadController controller;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.transparent,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: ListenableBuilder(
          listenable: controller,
          builder: (context, _) {
            final tasks = controller.historyTasks;
            if (tasks.isEmpty) {
              return const Center(child: Text('暂无下载历史'));
            }
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  children: [
                    Text(
                      '共 ${tasks.length} 条记录',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    const Spacer(),
                    TextButton.icon(
                      onPressed: () => _confirmClear(context),
                      icon: const Icon(Icons.delete_sweep_outlined),
                      label: const Text('清空历史'),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                Expanded(
                  child: ListView.separated(
                    itemCount: tasks.length,
                    separatorBuilder: (_, _) => const Divider(height: 1),
                    itemBuilder: (context, index) => _HistoryTile(
                      task: tasks[index],
                      controller: controller,
                    ),
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }

  Future<void> _confirmClear(BuildContext context) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('清空历史'),
        content: const Text('将删除全部已完成、已取消和失败的记录，下载的文件不受影响。'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('取消'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('清空'),
          ),
        ],
      ),
    );
    if (confirmed ?? false) {
      await controller.clearHistory();
    }
  }
}

class _HistoryTile extends StatelessWidget {
  const _HistoryTile({required this.task, required this.controller});

  final DownloadTask task;
  final DownloadController controller;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final label = task.title.isEmpty ? 'JM${task.albumId}' : task.title;
    final scope = task.photoIds.isEmpty ? '（全本）' : '（${task.photoIds.length} 章）';
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: _StatusIcon(status: task.status),
      title: Text('$label$scope'),
      subtitle: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SizedBox(height: 4),
          Text('${_statusLabel(task)} · ${_formatLabel(task.outputFormat)}'),
          if (task.error.isNotEmpty)
            Text(
              task.error,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(color: theme.colorScheme.error),
            ),
        ],
      ),
      trailing: _Actions(task: task, controller: controller),
    );
  }

  String _statusLabel(DownloadTask task) {
    final progress = task.total > 0 ? '${task.downloaded}/${task.total}' : '';
    switch (task.status) {
      case 'completed':
        return '已完成${progress.isEmpty ? '' : ' · $progress'}';
      case 'cancelled':
        return '已取消${progress.isEmpty ? '' : ' · $progress'}';
      case 'failed':
        return '失败';
      default:
        return task.status;
    }
  }

  String _formatLabel(String format) {
    switch (format) {
      case 'pdf':
        return 'PDF';
      case 'zip':
        return 'ZIP';
      default:
        return '图片';
    }
  }
}

class _StatusIcon extends StatelessWidget {
  const _StatusIcon({required this.status});

  final String status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    switch (status) {
      case 'completed':
        return Icon(Icons.check_circle_outline, color: scheme.primary);
      case 'failed':
        return Icon(Icons.error_outline, color: scheme.error);
      case 'cancelled':
        return Icon(Icons.cancel_outlined, color: scheme.outline);
      default:
        return const Icon(Icons.help_outline);
    }
  }
}

class _Actions extends StatelessWidget {
  const _Actions({required this.task, required this.controller});

  final DownloadTask task;
  final DownloadController controller;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (task.outputDir.isNotEmpty)
          IconButton(
            tooltip: '打开下载目录',
            onPressed: () => _openDirectory(context),
            icon: const Icon(Icons.folder_open_outlined),
          ),
        IconButton(
          tooltip: '重新下载',
          onPressed: () => _redownload(context),
          icon: const Icon(Icons.refresh),
        ),
        IconButton(
          tooltip: '删除记录',
          onPressed: () => controller.deleteTask(task.taskId),
          icon: const Icon(Icons.delete_outline),
        ),
      ],
    );
  }

  Future<void> _redownload(BuildContext context) async {
    final messenger = ScaffoldMessenger.of(context);
    await controller.redownload(task);
    final error = controller.lastError;
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          error.isEmpty ? '已重新加入下载，可在 Queue 查看进度' : '重新下载失败：$error',
        ),
      ),
    );
  }

  Future<void> _openDirectory(BuildContext context) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      // explorer on Windows, open on macOS, xdg-open on Linux.
      final command = Platform.isWindows
          ? 'explorer'
          : Platform.isMacOS
              ? 'open'
              : 'xdg-open';
      await Process.run(command, [task.outputDir]);
    } catch (error) {
      messenger.showSnackBar(
        SnackBar(content: Text('无法打开目录：$error')),
      );
    }
  }
}
