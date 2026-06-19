import 'package:flutter/material.dart';

import '../album_detail/models.dart';
import 'download_controller.dart';

class QueuePage extends StatelessWidget {
  const QueuePage({super.key, required this.controller});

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
            final tasks = controller.activeTasks;
            if (tasks.isEmpty) {
              return const Center(child: Text('暂无进行中的任务'));
            }
            return ListView.separated(
              itemCount: tasks.length,
              separatorBuilder: (_, _) => const Divider(height: 1),
              itemBuilder: (context, index) =>
                  _TaskTile(task: tasks[index], controller: controller),
            );
          },
        ),
      ),
    );
  }
}

class _TaskTile extends StatelessWidget {
  const _TaskTile({required this.task, required this.controller});

  final DownloadTask task;
  final DownloadController controller;

  @override
  Widget build(BuildContext context) {
    final label = task.title.isEmpty ? 'JM${task.albumId}' : task.title;
    final scope = task.photoIds.isEmpty ? '（全本）' : '（${task.photoIds.length} 章）';
    return ListTile(
      title: Text('$label$scope'),
      subtitle: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SizedBox(height: 6),
          LinearProgressIndicator(value: task.progress),
          const SizedBox(height: 6),
          Text(_statusLabel(task)),
          if (task.error.isNotEmpty)
            Text(
              task.error,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
        ],
      ),
      trailing: _buildAction(context),
    );
  }

  Widget? _buildAction(BuildContext context) {
    if (!task.isTerminal) {
      return TextButton(
        onPressed: () => _run(context, () => controller.cancel(task.taskId), '取消失败'),
        child: const Text('取消'),
      );
    }
    if (task.status == 'failed' || task.status == 'cancelled') {
      return TextButton(
        onPressed: () => _run(context, () => controller.retry(task.taskId), '重试失败'),
        child: const Text('重试'),
      );
    }
    return null;
  }

  /// Runs a controller action and surfaces any failure as a SnackBar. The
  /// controller swallows errors into [DownloadController.lastError], so we
  /// inspect it after the call to decide whether to warn the user.
  Future<void> _run(
    BuildContext context,
    Future<void> Function() action,
    String failurePrefix,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    await action();
    final error = controller.lastError;
    if (error.isNotEmpty) {
      messenger.showSnackBar(
        SnackBar(content: Text('$failurePrefix：$error')),
      );
    }
  }

  String _statusLabel(DownloadTask task) {
    final progress = task.total > 0 ? '${task.downloaded}/${task.total}' : '准备中';
    switch (task.status) {
      case 'queued':
        return '排队中';
      case 'running':
        return '下载中 · $progress';
      case 'completed':
        return '已完成 · $progress';
      case 'cancelled':
        return '已取消 · $progress';
      case 'failed':
        return '失败';
      default:
        return task.status;
    }
  }
}