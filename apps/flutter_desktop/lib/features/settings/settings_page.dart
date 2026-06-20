import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import 'settings_controller.dart';

// Concurrency bounds mirror the worker's clamp ranges; the sliders cannot
// produce a value the server would reject.
const int _minConcurrent = 1;
const int _maxConcurrent = 10;
const int _minThreads = 1;
const int _maxThreads = 50;

class SettingsPage extends StatefulWidget {
  const SettingsPage({super.key, required this.controller});

  final SettingsController controller;

  @override
  State<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<SettingsPage> {
  final TextEditingController _dirController = TextEditingController();
  String _format = 'images';
  int _maxConcurrentDownloads = 3;
  int _imageThreads = 30;
  // The id of the settings snapshot the form fields were last synced from, so
  // edits in progress are not clobbered when the controller notifies again.
  String _syncedFrom = '';

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_onControllerChanged);
    if (widget.controller.status == SettingsStatus.idle) {
      widget.controller.load();
    } else {
      _syncFromSettings();
    }
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onControllerChanged);
    _dirController.dispose();
    super.dispose();
  }

  void _onControllerChanged() {
    _syncFromSettings();
    setState(() {});
  }

  /// Copies the loaded settings into the editable fields once per snapshot.
  void _syncFromSettings() {
    final settings = widget.controller.settings;
    if (settings == null) {
      return;
    }
    final marker = '${settings.downloadDir}|${settings.defaultOutputFormat}'
        '|${settings.maxConcurrentDownloads}|${settings.imageThreads}';
    if (marker == _syncedFrom) {
      return;
    }
    _syncedFrom = marker;
    _dirController.text = settings.downloadDir;
    _format = settings.defaultOutputFormat;
    _maxConcurrentDownloads =
        settings.maxConcurrentDownloads.clamp(_minConcurrent, _maxConcurrent);
    _imageThreads = settings.imageThreads.clamp(_minThreads, _maxThreads);
  }

  Future<void> _browseForDir() async {
    final selected = await FilePicker.platform.getDirectoryPath(
      dialogTitle: '选择下载目录',
      initialDirectory:
          _dirController.text.trim().isEmpty ? null : _dirController.text.trim(),
    );
    if (selected != null && mounted) {
      setState(() => _dirController.text = selected);
    }
  }

  Future<void> _save() async {
    final messenger = ScaffoldMessenger.of(context);
    final ok = await widget.controller.save(
      downloadDir: _dirController.text.trim(),
      defaultOutputFormat: _format,
      maxConcurrentDownloads: _maxConcurrentDownloads,
      imageThreads: _imageThreads,
    );
    if (!mounted) {
      return;
    }
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          ok ? '设置已保存' : '保存失败：${widget.controller.errorMessage}',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final controller = widget.controller;
    return Material(
      color: Colors.transparent,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: switch (controller.status) {
          SettingsStatus.idle ||
          SettingsStatus.loading =>
            const Center(child: CircularProgressIndicator()),
          SettingsStatus.failed when controller.settings == null => Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    '加载设置失败：${controller.errorMessage}',
                    style: TextStyle(color: Theme.of(context).colorScheme.error),
                  ),
                  const SizedBox(height: 12),
                  FilledButton(
                    onPressed: controller.load,
                    child: const Text('重试'),
                  ),
                ],
              ),
            ),
          _ => _buildForm(context),
        },
      ),
    );
  }

  Widget _buildForm(BuildContext context) {
    final theme = Theme.of(context);
    final controller = widget.controller;
    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('设置', style: theme.textTheme.headlineSmall),
          const SizedBox(height: 4),
          Text(
            '下载目录、默认格式与并发设置会保存到本地 worker，重启后依然生效。',
            style: theme.textTheme.bodySmall
                ?.copyWith(color: theme.colorScheme.outline),
          ),
          const SizedBox(height: 24),
          Text('下载目录', style: theme.textTheme.titleSmall),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _dirController,
                  decoration: const InputDecoration(
                    hintText: r'例如 D:\JMDownload\downloads',
                    prefixIcon: Icon(Icons.folder_outlined),
                    border: OutlineInputBorder(),
                  ),
                ),
              ),
              const SizedBox(width: 12),
              OutlinedButton.icon(
                onPressed: _browseForDir,
                icon: const Icon(Icons.folder_open_outlined),
                label: const Text('浏览'),
              ),
            ],
          ),
          const SizedBox(height: 24),
          Text('默认输出格式', style: theme.textTheme.titleSmall),
          const SizedBox(height: 8),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'images', label: Text('图片'), icon: Icon(Icons.image_outlined)),
              ButtonSegment(value: 'pdf', label: Text('PDF'), icon: Icon(Icons.picture_as_pdf_outlined)),
              ButtonSegment(value: 'zip', label: Text('ZIP'), icon: Icon(Icons.folder_zip_outlined)),
            ],
            selected: {_format},
            onSelectionChanged: (selection) =>
                setState(() => _format = selection.first),
          ),
          const SizedBox(height: 24),
          Text('同时最大下载数', style: theme.textTheme.titleSmall),
          Text(
            '同时进行的下载任务上限，超出的任务会排队等待。',
            style: theme.textTheme.bodySmall
                ?.copyWith(color: theme.colorScheme.outline),
          ),
          Row(
            children: [
              Expanded(
                child: Slider(
                  value: _maxConcurrentDownloads.toDouble(),
                  min: _minConcurrent.toDouble(),
                  max: _maxConcurrent.toDouble(),
                  divisions: _maxConcurrent - _minConcurrent,
                  label: '$_maxConcurrentDownloads',
                  onChanged: (value) => setState(
                      () => _maxConcurrentDownloads = value.round()),
                ),
              ),
              SizedBox(
                width: 32,
                child: Text('$_maxConcurrentDownloads',
                    textAlign: TextAlign.end),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Text('下载速度（每个任务的并发图片数）', style: theme.textTheme.titleSmall),
          Text(
            '单个任务并行下载的图片数，越高越快但更吃带宽和 CPU。',
            style: theme.textTheme.bodySmall
                ?.copyWith(color: theme.colorScheme.outline),
          ),
          Row(
            children: [
              Expanded(
                child: Slider(
                  value: _imageThreads.toDouble(),
                  min: _minThreads.toDouble(),
                  max: _maxThreads.toDouble(),
                  divisions: _maxThreads - _minThreads,
                  label: '$_imageThreads',
                  onChanged: (value) =>
                      setState(() => _imageThreads = value.round()),
                ),
              ),
              SizedBox(
                width: 32,
                child: Text('$_imageThreads', textAlign: TextAlign.end),
              ),
            ],
          ),
          const SizedBox(height: 32),
          Align(
            alignment: Alignment.centerLeft,
            child: FilledButton.icon(
              onPressed: controller.saving ? null : _save,
              icon: controller.saving
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.save_outlined),
              label: const Text('保存'),
            ),
          ),
        ],
      ),
    );
  }
}
