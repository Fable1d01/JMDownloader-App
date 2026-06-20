class WorkerSettings {
  const WorkerSettings({
    required this.downloadDir,
    required this.defaultOutputFormat,
    required this.maxConcurrentDownloads,
    required this.imageThreads,
  });

  final String downloadDir;
  final String defaultOutputFormat;

  /// How many download tasks may run at once. Clamped server-side.
  final int maxConcurrentDownloads;

  /// Parallel image downloads inside a single task — the "speed" knob. Clamped
  /// server-side.
  final int imageThreads;

  WorkerSettings copyWith({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
  }) {
    return WorkerSettings(
      downloadDir: downloadDir ?? this.downloadDir,
      defaultOutputFormat: defaultOutputFormat ?? this.defaultOutputFormat,
      maxConcurrentDownloads:
          maxConcurrentDownloads ?? this.maxConcurrentDownloads,
      imageThreads: imageThreads ?? this.imageThreads,
    );
  }

  factory WorkerSettings.fromJson(Map<String, Object?> json) {
    return WorkerSettings(
      downloadDir: json['download_dir'] as String? ?? '',
      defaultOutputFormat: json['default_output_format'] as String? ?? 'images',
      maxConcurrentDownloads:
          (json['max_concurrent_downloads'] as num?)?.toInt() ?? 3,
      imageThreads: (json['image_threads'] as num?)?.toInt() ?? 30,
    );
  }
}
