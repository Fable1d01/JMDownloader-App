import 'package:flutter/foundation.dart';

import 'models.dart';

abstract class AlbumApi {
  Future<AlbumDetail> getAlbumDetail(String albumId);
}

enum AlbumDetailStatus {
  idle,
  loading,
  loaded,
  failed,
}

class AlbumDetailController extends ChangeNotifier {
  AlbumDetailController({required AlbumApi api}) : _api = api;

  final AlbumApi _api;

  AlbumDetailStatus status = AlbumDetailStatus.idle;
  AlbumDetail? album;
  String errorMessage = '';

  Future<void> fetch(String input) async {
    final id = _extractId(input);
    if (id.isEmpty) {
      status = AlbumDetailStatus.failed;
      errorMessage = '请输入有效的 JM ID';
      notifyListeners();
      return;
    }

    status = AlbumDetailStatus.loading;
    errorMessage = '';
    notifyListeners();

    try {
      album = await _api.getAlbumDetail(id);
      status = AlbumDetailStatus.loaded;
    } catch (error) {
      status = AlbumDetailStatus.failed;
      errorMessage = error.toString();
    }
    notifyListeners();
  }

  String _extractId(String input) {
    return RegExp(r'\d+')
        .allMatches(input)
        .map((match) => match.group(0) ?? '')
        .join();
  }
}
