import 'package:package_info_plus/package_info_plus.dart';

import '../../domain/models/app_version_info.dart';
import 'api_client.dart';

/// Checks `GET /app/caretaker-version` on startup and gracefully ignores 404 or network errors.
class UpdateCheckerService {
  UpdateCheckerService({
    required ApiClient apiClient,
    Future<String> Function()? currentVersionProvider,
  })  : _apiClient = apiClient,
        _currentVersionProvider = currentVersionProvider;

  final ApiClient _apiClient;
  final Future<String> Function()? _currentVersionProvider;

  Future<AppVersionInfo?> checkForUpdate() async {
    try {
      final response = await _apiClient.fetchCaretakerVersion();
      if (response.statusCode != 200) {
        // Gracefully ignore 404 or non-200 responses.
        return null;
      }
      final data = response.data;
      if (data is! Map) return null;
      final normalized = data.map((k, v) => MapEntry(k.toString(), v));
      final info = AppVersionInfo.fromJson(normalized);
      if (info.latestVersion.isEmpty || info.downloadUrl.isEmpty) {
        return null;
      }

      final versionProvider = _currentVersionProvider;
      final currentVersion = versionProvider != null
          ? await versionProvider()
          : (await PackageInfo.fromPlatform()).version;

      if (AppVersionInfo.isNewerVersion(currentVersion, info.latestVersion)) {
        return info;
      }
      return null;
    } catch (_) {
      // Never block caretaker workflow when offline or endpoint is unavailable.
      return null;
    }
  }
}
