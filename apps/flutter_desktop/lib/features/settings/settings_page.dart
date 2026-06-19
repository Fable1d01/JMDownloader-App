import 'package:flutter/material.dart';

import 'settings_controller.dart';

class SettingsPage extends StatefulWidget {
  const SettingsPage({super.key, required this.controller});

  final SettingsController controller;

  @override
  State<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<SettingsPage> {
  final TextEditingController _dirController = TextEditingController();
  String _format = 'images';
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
    final marker = '${settings.downloadDir}|${settings.defaultOutputFormat}';
    if (marker == _syncedFrom) {
      return;
    }
    _syncedFrom = marker;
    _dirController.text = settings.downloadDir;
    _format = settings.defaultOutputFormat;
  }

  Future<void> _save() async {
    final messenger = ScaffoldMessenger.of(context);
    final ok = await widget.controller.save(
      downloadDir: _dirController.text.trim(),
      defaultOutputFormat: _format,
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
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('设置', style: theme.textTheme.headlineSmall),
        const SizedBox(height: 4),
        Text(
          '下载目录与默认格式会保存到本地 worker，重启后依然生效。',
          style: theme.textTheme.bodySmall
              ?.copyWith(color: theme.colorScheme.outline),
        ),
        const SizedBox(height: 24),
        Text('下载目录', style: theme.textTheme.titleSmall),
        const SizedBox(height: 8),
        TextField(
          controller: _dirController,
          decoration: const InputDecoration(
            hintText: r'例如 D:\JMDownload\downloads',
            prefixIcon: Icon(Icons.folder_outlined),
            border: OutlineInputBorder(),
          ),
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
    );
  }
}
