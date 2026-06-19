import 'package:flutter/material.dart';

import '../features/album_detail/album_detail_controller.dart';
import '../features/album_detail/album_detail_page.dart';
import '../features/download/download_controller.dart';
import '../features/download/queue_page.dart';
import '../features/search/search_controller.dart';
import '../features/search/search_page.dart';

class AppShell extends StatefulWidget {
  const AppShell({
    super.key,
    required this.albumDetailController,
    required this.downloadController,
    required this.searchController,
  });

  final AlbumDetailController albumDetailController;
  final DownloadController downloadController;
  final SearchResultsController searchController;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _selectedIndex = 0;

  /// Switches to the ID Detail page and loads the album. Used when a search
  /// result is tapped so the user lands on the familiar download view.
  void _openAlbum(String albumId) {
    widget.albumDetailController.fetch(albumId);
    setState(() => _selectedIndex = 0);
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
                icon: Icon(Icons.article_outlined),
                selectedIcon: Icon(Icons.article),
                label: Text('ID Detail'),
              ),
              NavigationRailDestination(
                icon: Icon(Icons.search),
                label: Text('Search'),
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
        return AlbumDetailPage(
          controller: widget.albumDetailController,
          downloadController: widget.downloadController,
        );
      case 1:
        return SearchPage(
          controller: widget.searchController,
          onOpenAlbum: _openAlbum,
        );
      case 2:
        return QueuePage(controller: widget.downloadController);
      default:
        return const Center(child: Text('敬请期待'));
    }
  }
}