import 'package:flutter/material.dart';

import '../features/album_detail/album_detail_controller.dart';
import '../features/album_detail/album_detail_page.dart';
import '../features/download/download_controller.dart';
import '../features/download/history_page.dart';
import '../features/download/queue_page.dart';
import '../features/favorites/favorites_controller.dart';
import '../features/favorites/favorites_page.dart';
import '../features/search/search_controller.dart';
import '../features/search/search_page.dart';
import '../features/settings/settings_controller.dart';
import '../features/settings/settings_page.dart';

class AppShell extends StatefulWidget {
  const AppShell({
    super.key,
    required this.albumDetailController,
    required this.downloadController,
    required this.favoritesController,
    required this.searchController,
    required this.settingsController,
  });

  final AlbumDetailController albumDetailController;
  final DownloadController downloadController;
  final FavoritesController favoritesController;
  final SearchResultsController searchController;
  final SettingsController settingsController;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _selectedIndex = 0;

  @override
  void initState() {
    super.initState();
    // 设置加载完成后重新构建，让详情页的格式下拉框能用上
    // 已保存的默认值，即便用户从未打开过设置页。
    widget.settingsController.addListener(_onSettingsChanged);
  }

  @override
  void dispose() {
    widget.settingsController.removeListener(_onSettingsChanged);
    super.dispose();
  }

  void _onSettingsChanged() => setState(() {});

  /// 拉取本子并跳转到详情页。在点击搜索结果（或提交 JM 号）时调用。
  void _openAlbum(String albumId) {
    widget.albumDetailController.fetch(albumId);
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => AlbumDetailPage(
          controller: widget.albumDetailController,
          downloadController: widget.downloadController,
          initialOutputFormat:
              widget.settingsController.settings?.defaultOutputFormat ??
                  'images',
          initialMerge:
              widget.settingsController.settings?.defaultMerge ?? false,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Row(
        children: [
          NavigationRail(
            selectedIndex: _selectedIndex,
            onDestinationSelected: (index) =>
                setState(() => _selectedIndex = index),
            destinations: const [
              NavigationRailDestination(
                icon: Icon(Icons.search),
                label: Text('Search'),
              ),
              NavigationRailDestination(
                icon: Icon(Icons.favorite_outline),
                label: Text('Favorites'),
              ),
              NavigationRailDestination(
                icon: Icon(Icons.downloading),
                label: Text('Queue'),
              ),
              NavigationRailDestination(
                icon: Icon(Icons.history),
                label: Text('History'),
              ),
              NavigationRailDestination(
                icon: Icon(Icons.settings),
                label: Text('Settings'),
              ),
            ],
          ),
          const VerticalDivider(width: 1),
          Expanded(child: _buildBody()),
        ],
      ),
    );
  }

  Widget _buildBody() {
    switch (_selectedIndex) {
      case 0:
        return SearchPage(
          controller: widget.searchController,
          onOpenAlbum: _openAlbum,
        );
      case 1:
        return FavoritesPageView(
          controller: widget.favoritesController,
          onOpenAlbum: _openAlbum,
        );
      case 2:
        return QueuePage(controller: widget.downloadController);
      case 3:
        return HistoryPage(controller: widget.downloadController);
      case 4:
        return SettingsPage(controller: widget.settingsController);
      default:
        return const Center(child: Text('敬请期待'));
    }
  }
}
