import 'package:flutter/material.dart';

import '../search/models.dart';
import 'favorites_controller.dart';
import 'models.dart';

class FavoritesPageView extends StatefulWidget {
  const FavoritesPageView({
    super.key,
    required this.controller,
    required this.onOpenAlbum,
  });

  final FavoritesController controller;

  /// 点击某个收藏时带上 JM id 调用；由 shell 打开详情页。
  final ValueChanged<String> onOpenAlbum;

  @override
  State<FavoritesPageView> createState() => _FavoritesPageViewState();
}

class _FavoritesPageViewState extends State<FavoritesPageView> {
  @override
  void initState() {
    super.initState();
    if (!widget.controller.authLoaded) {
      widget.controller.loadAuthStatus();
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final controller = widget.controller;
        if (!controller.authLoaded) {
          return const Center(child: CircularProgressIndicator());
        }
        if (!controller.auth.loggedIn) {
          return _LoginForm(controller: controller);
        }
        return _FavoritesBody(
          controller: controller,
          onOpenAlbum: widget.onOpenAlbum,
        );
      },
    );
  }
}

class _LoginForm extends StatefulWidget {
  const _LoginForm({required this.controller});

  final FavoritesController controller;

  @override
  State<_LoginForm> createState() => _LoginFormState();
}

class _LoginFormState extends State<_LoginForm> {
  final TextEditingController _usernameController = TextEditingController();
  final TextEditingController _passwordController = TextEditingController();

  @override
  void dispose() {
    _usernameController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final username = _usernameController.text.trim();
    final password = _passwordController.text;
    if (username.isEmpty || password.isEmpty) {
      return;
    }
    await widget.controller.login(username, password);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final controller = widget.controller;
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 360),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Icon(Icons.favorite_outline,
                size: 48, color: theme.colorScheme.primary),
            const SizedBox(height: 12),
            Text(
              '登录禁漫账号查看收藏',
              textAlign: TextAlign.center,
              style: theme.textTheme.titleMedium,
            ),
            const SizedBox(height: 4),
            Text(
              '密码只用于本次登录，不会保存。',
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall
                  ?.copyWith(color: theme.colorScheme.outline),
            ),
            const SizedBox(height: 24),
            TextField(
              controller: _usernameController,
              decoration: const InputDecoration(
                labelText: '用户名',
                prefixIcon: Icon(Icons.person_outline),
                border: OutlineInputBorder(),
              ),
              textInputAction: TextInputAction.next,
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _passwordController,
              obscureText: true,
              decoration: const InputDecoration(
                labelText: '密码',
                prefixIcon: Icon(Icons.lock_outline),
                border: OutlineInputBorder(),
              ),
              textInputAction: TextInputAction.done,
              onSubmitted: (_) => _submit(),
            ),
            if (controller.loginError.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                controller.loginError,
                style: TextStyle(color: theme.colorScheme.error),
              ),
            ],
            const SizedBox(height: 20),
            FilledButton.icon(
              onPressed: controller.loggingIn ? null : _submit,
              icon: controller.loggingIn
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.login),
              label: const Text('登录'),
            ),
          ],
        ),
      ),
    );
  }
}

class _FavoritesBody extends StatelessWidget {
  const _FavoritesBody({required this.controller, required this.onOpenAlbum});

  final FavoritesController controller;
  final ValueChanged<String> onOpenAlbum;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  '${controller.auth.username} 的收藏',
                  style: theme.textTheme.titleMedium,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              IconButton(
                tooltip: '刷新',
                onPressed: () =>
                    controller.loadFavorites(page: controller.page?.page ?? 1),
                icon: const Icon(Icons.refresh),
              ),
              TextButton.icon(
                onPressed: controller.logout,
                icon: const Icon(Icons.logout),
                label: const Text('退出登录'),
              ),
            ],
          ),
          if ((controller.page?.folders.length ?? 0) > 1) ...[
            const SizedBox(height: 8),
            _FolderBar(controller: controller),
          ],
          const SizedBox(height: 12),
          Expanded(child: _buildResults(context)),
        ],
      ),
    );
  }

  Widget _buildResults(BuildContext context) {
    final theme = Theme.of(context);
    switch (controller.status) {
      case FavoritesStatus.idle:
      case FavoritesStatus.loading:
        return const Center(child: CircularProgressIndicator());
      case FavoritesStatus.failed:
        return Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.error_outline,
                  size: 48, color: theme.colorScheme.error),
              const SizedBox(height: 12),
              Text(
                controller.errorMessage,
                style: TextStyle(color: theme.colorScheme.error),
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: () => controller.loadFavorites(),
                child: const Text('重试'),
              ),
            ],
          ),
        );
      case FavoritesStatus.loaded:
        final page = controller.page!;
        if (page.results.isEmpty) {
          return Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(Icons.favorite_border,
                    size: 48, color: theme.colorScheme.outline),
                const SizedBox(height: 12),
                Text(
                  '这个收藏夹还是空的',
                  style: TextStyle(color: theme.colorScheme.outline),
                ),
              ],
            ),
          );
        }
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              '共 ${page.total} 个收藏 · 第 ${page.page}/${page.pageCount} 页',
              style: theme.textTheme.bodySmall,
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
                itemBuilder: (context, index) => _FavoriteCard(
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
}

/// 收藏夹切换。禁漫账号默认只有「全部」，有自建收藏夹时才显示。
class _FolderBar extends StatelessWidget {
  const _FolderBar({required this.controller});

  final FavoritesController controller;

  @override
  Widget build(BuildContext context) {
    final folders = controller.page?.folders ?? const <FavoriteFolder>[];
    return Align(
      alignment: Alignment.centerLeft,
      child: Wrap(
        spacing: 8,
        children: [
          for (final folder in folders)
            ChoiceChip(
              label: Text(folder.name.isEmpty ? '全部' : folder.name),
              selected: folder.folderId == controller.folderId,
              onSelected: (_) => controller.selectFolder(folder.folderId),
            ),
        ],
      ),
    );
  }
}

class _Pager extends StatelessWidget {
  const _Pager({required this.page, required this.controller});

  final FavoritesPage page;
  final FavoritesController controller;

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

class _FavoriteCard extends StatelessWidget {
  const _FavoriteCard({required this.item, required this.onTap});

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
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}