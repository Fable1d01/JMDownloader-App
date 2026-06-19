class WorkerSettings {
  const WorkerSettings({
    required this.downloadDir,
    required this.defaultOutputFormat,
  });

  final String downloadDir;
  final String defaultOutputFormat;

  WorkerSettings copyWith({String? downloadDir, String? defaultOutputFormat}) {
    return WorkerSettings(
      downloadDir: downloadDir ?? this.downloadDir,
      defaultOutputFormat: defaultOutputFormat ?? this.defaultOutputFormat,
    );
  }

  factory WorkerSettings.fromJson(Map<String, Object?> json) {
    return WorkerSettings(
      downloadDir: json['download_dir'] as String? ?? '',
      defaultOutputFormat: json['default_output_format'] as String? ?? 'images',
    );
  }
}
