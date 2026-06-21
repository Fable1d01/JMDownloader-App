class WorkerSettings {
  const WorkerSettings({
    required this.downloadDir,
    required this.defaultOutputFormat,
    required this.maxConcurrentDownloads,
    required this.imageThreads,
    required this.imageFormat,
    required this.defaultMerge,
  });

  final String downloadDir;
  final String defaultOutputFormat;

  /// 同时可运行的下载任务数。服务端会做 clamp 限制。
  final int maxConcurrentDownloads;

  /// 单个任务内并行下载的图片数 —— 即“速度”调节项。服务端会做
  /// clamp 限制。
  final int imageThreads;

  /// 每一页保存的文件格式（png/jpg/webp）。JM 提供的是 webp；worker
  /// 会转码为此格式。服务端会做归一化处理。
  final String imageFormat;

  /// pdf/zip 下载的默认打包方式：true 将所有章节合并为单个文件，
  /// false 则每章保留一个文件。仅对 pdf/zip 生效。
  final bool defaultMerge;

  WorkerSettings copyWith({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
    String? imageFormat,
    bool? defaultMerge,
  }) {
    return WorkerSettings(
      downloadDir: downloadDir ?? this.downloadDir,
      defaultOutputFormat: defaultOutputFormat ?? this.defaultOutputFormat,
      maxConcurrentDownloads:
          maxConcurrentDownloads ?? this.maxConcurrentDownloads,
      imageThreads: imageThreads ?? this.imageThreads,
      imageFormat: imageFormat ?? this.imageFormat,
      defaultMerge: defaultMerge ?? this.defaultMerge,
    );
  }

  factory WorkerSettings.fromJson(Map<String, Object?> json) {
    return WorkerSettings(
      downloadDir: json['download_dir'] as String? ?? '',
      defaultOutputFormat: json['default_output_format'] as String? ?? 'images',
      maxConcurrentDownloads:
          (json['max_concurrent_downloads'] as num?)?.toInt() ?? 3,
      imageThreads: (json['image_threads'] as num?)?.toInt() ?? 30,
      imageFormat: json['image_format'] as String? ?? 'png',
      defaultMerge: json['default_merge'] as bool? ?? false,
    );
  }
}
