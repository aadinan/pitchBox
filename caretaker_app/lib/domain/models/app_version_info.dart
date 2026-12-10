/// Response model for `GET /app/caretaker-version`.
class AppVersionInfo {
  const AppVersionInfo({
    required this.latestVersion,
    required this.downloadUrl,
    this.releaseNotes,
    this.forceUpdate = false,
  });

  final String latestVersion;
  final String downloadUrl;
  final String? releaseNotes;
  final bool forceUpdate;

  factory AppVersionInfo.fromJson(Map<String, dynamic> json) {
    return AppVersionInfo(
      latestVersion: (json['latest_version'] ?? json['version'] ?? '').toString().trim(),
      downloadUrl: (json['download_url'] ?? json['apk_url'] ?? json['url'] ?? '').toString().trim(),
      releaseNotes: json['release_notes']?.toString(),
      forceUpdate: json['force_update'] == true,
    );
  }

  /// Compares semantic versions like `1.2.0` vs `1.0.0`.
  static bool isNewerVersion(String current, String latest) {
    final currentParts = _parseSemver(current);
    final latestParts = _parseSemver(latest);
    if (latestParts.isEmpty) return false;
    final maxLen = currentParts.length > latestParts.length
        ? currentParts.length
        : latestParts.length;
    for (var i = 0; i < maxLen; i++) {
      final c = i < currentParts.length ? currentParts[i] : 0;
      final l = i < latestParts.length ? latestParts[i] : 0;
      if (l > c) return true;
      if (l < c) return false;
    }
    return false;
  }

  static List<int> _parseSemver(String raw) {
    final core = raw.split('+').first.split('-').first.trim();
    if (core.isEmpty) return const [];
    return core
        .split('.')
        .map((segment) => int.tryParse(segment.trim()) ?? 0)
        .toList();
  }
}
