import 'package:flutter/material.dart';

import '../download/download_controller.dart';
import 'album_detail_controller.dart';

class AlbumDetailPage extends StatefulWidget {
  const AlbumDetailPage({
    super.key,
    required this.controller,
    required this.downloadController,
    this.initialOutputFormat = 'images',
  });

  final AlbumDetailController controller;
  final DownloadController downloadController;

  /// Output format the dropdown starts on, sourced from the saved default in
  /// settings so a user's preferred format is preselected.
  final String initialOutputFormat;

  @override
  State<AlbumDetailPage> createState() => _AlbumDetailPageState();
}

class _AlbumDetailPageState extends State<AlbumDetailPage> {
  final TextEditingController _textController = TextEditingController();
  final Set<String> _selected = {};
  String _selectionAlbumId = '';
  late String _outputFormat = widget.initialOutputFormat;

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_onControllerChanged);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onControllerChanged);
    _textController.dispose();
    super.dispose();
  }

  void _onControllerChanged() {
    // Reset the chapter selection whenever a different album loads.
    final loadedId = widget.controller.album?.albumId ?? '';
    if (loadedId != _selectionAlbumId) {
      _selectionAlbumId = loadedId;
      _selected.clear();
    }
    setState(() {});
  }

  Future<void> _fetchFromInput() async {
    await widget.controller.fetch(_textController.text);
    if (!mounted) {
      return;
    }
    if (widget.controller.status == AlbumDetailStatus.loaded) {
      _textController.clear();
    }
  }

  Future<void> _download({required List<String> photoIds}) async {
    final album = widget.controller.album;
    if (album == null) {
      return;
    }
    await widget.downloadController.startDownload(
      album.albumId,
      photoIds: photoIds,
      output: _outputFormat,
    );
    if (!mounted) {
      return;
    }
    final error = widget.downloadController.lastError;
    final text = error.isEmpty
        ? '已加入下载队列：JM${album.albumId}'
        : '创建下载任务失败：$error';
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  @override
  Widget build(BuildContext context) {
    final controller = widget.controller;
    final album = controller.album;

    return Material(
      color: Colors.transparent,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _textController,
                  decoration: const InputDecoration(
                    labelText: 'JM ID',
                    border: OutlineInputBorder(),
                  ),
                  onSubmitted: (_) => _fetchFromInput(),
                ),
              ),
              const SizedBox(width: 12),
              FilledButton(
                onPressed: controller.status == AlbumDetailStatus.loading
                    ? null
                    : _fetchFromInput,
                child: const Text('查询'),
              ),
            ],
          ),
          const SizedBox(height: 24),
          if (controller.status == AlbumDetailStatus.loading)
            const LinearProgressIndicator(),
          if (controller.status == AlbumDetailStatus.failed)
            Text(
              controller.errorMessage,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          if (album != null) ...[
            Text(album.title, style: Theme.of(context).textTheme.headlineSmall),
            const SizedBox(height: 8),
            Text('JM${album.albumId}'),
            const SizedBox(height: 8),
            Text('页数：${album.pageCount}'),
            const SizedBox(height: 16),
            Row(
              children: [
                FilledButton.icon(
                  onPressed: () => _download(photoIds: const []),
                  icon: const Icon(Icons.download),
                  label: const Text('下载全部'),
                ),
                const SizedBox(width: 12),
                OutlinedButton.icon(
                  onPressed: _selected.isEmpty
                      ? null
                      : () => _download(photoIds: _selected.toList()),
                  icon: const Icon(Icons.download_for_offline_outlined),
                  label: Text('下载选中 (${_selected.length})'),
                ),
                const SizedBox(width: 12),
                DropdownButton<String>(
                  value: _outputFormat,
                  onChanged: (value) {
                    if (value != null) {
                      setState(() => _outputFormat = value);
                    }
                  },
                  items: const [
                    DropdownMenuItem(value: 'images', child: Text('图片')),
                    DropdownMenuItem(value: 'pdf', child: Text('PDF')),
                    DropdownMenuItem(value: 'zip', child: Text('ZIP')),
                  ],
                ),
              ],
            ),
            const SizedBox(height: 16),
            Text('章节', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Expanded(
              child: ListView.builder(
                itemCount: album.episodes.length,
                itemBuilder: (context, index) {
                  final episode = album.episodes[index];
                  final selected = _selected.contains(episode.photoId);
                  return CheckboxListTile(
                    dense: true,
                    value: selected,
                    onChanged: (checked) {
                      setState(() {
                        if (checked ?? false) {
                          _selected.add(episode.photoId);
                        } else {
                          _selected.remove(episode.photoId);
                        }
                      });
                    },
                    title: Text(episode.title),
                    subtitle: Text('photo ${episode.photoId}'),
                  );
                },
              ),
            ),
          ],
        ],
        ),
      ),
    );
  }
}