import 'package:flutter/material.dart';

import 'models.dart';
import 'search_controller.dart';

class SearchPage extends StatefulWidget {
  const SearchPage({
    super.key,
    required this.controller,
    required this.onOpenAlbum,
  });

  final SearchResultsController controller;

  /// 点击某个结果或提交纯数字查询时，会带上 JM id 调用此回调；
  /// 由 shell 打开对应本子的详情页。
  final ValueChanged<String> onOpenAlbum;

  @override
  State<SearchPage> createState() => _SearchPageState();
}

class _SearchPageState extends State<SearchPage> {
  final TextEditingController _queryController = TextEditingController();
  SearchType _type = SearchType.site;

  // 匹配纯数字（可带 JM 前缀）的查询。这类输入会被当作直接打开本子
  // 的查找，而非关键词搜索。
  static final RegExp _idQuery = RegExp(r'^\s*(?:JM)?\s*\d+\s*$',
      caseSensitive: false);

  @override
  void dispose() {
    _queryController.dispose();
    super.dispose();
  }

  /// 切换当前生效的筛选项。如果某个关键词查询已经展示了结果，
  /// 就用新的范围重新执行，让切换立即生效。
  void _onTypeChanged(SearchType type) {
    setState(() => _type = type);
    final text = _queryController.text.trim();
    if (text.isEmpty || _idQuery.hasMatch(text)) {
      return;
    }
    if (widget.controller.status == SearchStatus.loaded ||
        widget.controller.status == SearchStatus.failed) {
      widget.controller.search(text, type: type);
    }
  }

  void _submit() {
    final text = _queryController.text.trim();
    if (text.isEmpty) {
      widget.controller.search(text, type: _type); // 触发空输入提示
      return;
    }
    // 纯 JM 号直接跳转到详情页；其它内容则执行带范围的关键词搜索。
    if (_idQuery.hasMatch(text)) {
      final id = RegExp(r'\d+').allMatches(text).map((m) => m.group(0)).join();
      widget.onOpenAlbum(id);
      return;
    }
    widget.controller.search(text, type: _type);
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextField(
            controller: _queryController,
            decoration: InputDecoration(
              hintText: '搜索关键词，或直接输入 JM 号',
              prefixIcon: const Icon(Icons.search),
              border: const OutlineInputBorder(),
              suffixIcon: Padding(
                padding: const EdgeInsets.all(4),
                child: FilledButton(
                  onPressed: _submit,
                  child: const Text('搜索'),
                ),
              ),
            ),
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _submit(),
          ),
          const SizedBox(height: 12),
          _FilterBar(
            selected: _type,
            onChanged: _onTypeChanged,
          ),
          const SizedBox(height: 20),
          Expanded(
            child: _SearchBody(
              controller: widget.controller,
              onOpenAlbum: widget.onOpenAlbum,
            ),
          ),
        ],
      ),
    );
  }
}

/// 让用户把下一次搜索限定到某个字段。JM 号查询会忽略这里，直接打开本子。
class _FilterBar extends StatelessWidget {
  const _FilterBar({required this.selected, required this.onChanged});

  final SearchType selected;
  final ValueChanged<SearchType> onChanged;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: Alignment.centerLeft,
      child: Wrap(
        spacing: 8,
        children: [
          for (final type in SearchType.values)
            ChoiceChip(
              label: Text(type.label),
              selected: type == selected,
              onSelected: (_) => onChanged(type),
            ),
        ],
      ),
    );
  }
}

class _SearchBody extends StatelessWidget {
  const _SearchBody({required this.controller, required this.onOpenAlbum});

  final SearchResultsController controller;
  final ValueChanged<String> onOpenAlbum;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        switch (controller.status) {
          case SearchStatus.idle:
            return const _Hint(
              icon: Icons.travel_explore,
              text: '输入关键词开始搜索',
            );
          case SearchStatus.loading:
            return const Center(child: CircularProgressIndicator());
          case SearchStatus.failed:
            return _Hint(
              icon: Icons.error_outline,
              text: controller.errorMessage,
              color: Theme.of(context).colorScheme.error,
            );
          case SearchStatus.loaded:
            final page = controller.page!;
            if (page.results.isEmpty) {
              return const _Hint(
                icon: Icons.search_off,
                text: '没有找到相关本子',
              );
            }
            return _ResultsView(
              page: page,
              controller: controller,
              onOpenAlbum: onOpenAlbum,
            );
        }
      },
    );
  }
}

class _ResultsView extends StatelessWidget {
  const _ResultsView({
    required this.page,
    required this.controller,
    required this.onOpenAlbum,
  });

  final SearchResultPage page;
  final SearchResultsController controller;
  final ValueChanged<String> onOpenAlbum;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          '共 ${page.total} 个结果 · 第 ${page.page}/${page.pageCount} 页',
          style: Theme.of(context).textTheme.bodySmall,
        ),
        const SizedBox(height: 12),
        Expanded(
          child: GridView.builder(
            gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
              maxCrossAxisExtent: 220,
              mainAxisExtent: 320,
              crossAxisSpacing: 16,
              mainAxisSpacing: 16,
            ),
            itemCount: page.results.length,
            itemBuilder: (context, index) => _ResultCard(
              item: page.results[index],
              onTap: () => onOpenAlbum(page.results[index].albumId),
            ),
          ),
        ),
        if (page.pageCount > 1) ...[
          const SizedBox(height: 12),
          _Pager(page: page, controller: controller),
        ],
      ],
    );
  }
}

class _Pager extends StatelessWidget {
  const _Pager({required this.page, required this.controller});

  final SearchResultPage page;
  final SearchResultsController controller;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        IconButton(
          onPressed: page.page > 1
              ? () => controller.goToPage(page.page - 1)
              : null,
          icon: const Icon(Icons.chevron_left),
        ),
        Text('${page.page} / ${page.pageCount}'),
        IconButton(
          onPressed: page.page < page.pageCount
              ? () => controller.goToPage(page.page + 1)
              : null,
          icon: const Icon(Icons.chevron_right),
        ),
      ],
    );
  }
}

class _ResultCard extends StatelessWidget {
  const _ResultCard({required this.item, required this.onTap});

  final SearchResultItem item;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      clipBehavior: Clip.antiAlias,
      elevation: 0,
      color: theme.colorScheme.surfaceContainerHighest,
      child: InkWell(
        onTap: onTap,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Expanded(
              child: Image.network(
                item.coverUrl,
                fit: BoxFit.cover,
                errorBuilder: (context, _, _) => Container(
                  color: theme.colorScheme.surfaceContainer,
                  child: const Icon(Icons.broken_image_outlined, size: 40),
                ),
                loadingBuilder: (context, child, progress) {
                  if (progress == null) return child;
                  return const Center(child: CircularProgressIndicator());
                },
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    item.title,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: theme.textTheme.bodyMedium
                        ?.copyWith(fontWeight: FontWeight.w600),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'JM${item.albumId}',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.outline,
                    ),
                  ),
                  if (item.tags.isNotEmpty) ...[
                    const SizedBox(height: 6),
                    Text(
                      item.tags.take(3).join(' · '),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.bodySmall,
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Hint extends StatelessWidget {
  const _Hint({required this.icon, required this.text, this.color});

  final IconData icon;
  final String text;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final effectiveColor = color ?? Theme.of(context).colorScheme.outline;
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 48, color: effectiveColor),
          const SizedBox(height: 12),
          Text(text, style: TextStyle(color: effectiveColor)),
        ],
      ),
    );
  }
}
