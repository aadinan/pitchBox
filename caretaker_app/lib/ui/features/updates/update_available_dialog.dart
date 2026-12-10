import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/theme/app_theme.dart';
import '../../../domain/models/app_version_info.dart';

/// Non-blocking update dialog linking directly to the latest Caretaker APK.
class UpdateAvailableDialog extends StatelessWidget {
  const UpdateAvailableDialog({
    super.key,
    required this.versionInfo,
  });

  final AppVersionInfo versionInfo;

  Future<void> _openDownloadUrl(BuildContext context) async {
    final uri = Uri.tryParse(versionInfo.downloadUrl);
    if (uri == null) return;
    await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (context.mounted && !versionInfo.forceUpdate) {
      Navigator.of(context).pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      title: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: const Color(0xFFD1FAE5),
              borderRadius: BorderRadius.circular(10),
            ),
            child: const Icon(
              Icons.system_update_rounded,
              color: AppTheme.emeraldPrimary,
              size: 22,
            ),
          ),
          const SizedBox(width: 12),
          const Expanded(
            child: Text(
              'Update Available',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
          ),
        ],
      ),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'BoxMyPitch Caretaker v${versionInfo.latestVersion} is ready to install.',
            style: const TextStyle(
              fontSize: 14,
              color: AppTheme.inkPrimary,
              fontWeight: FontWeight.w600,
            ),
          ),
          if (versionInfo.releaseNotes != null &&
              versionInfo.releaseNotes!.trim().isNotEmpty) ...[
            const SizedBox(height: 10),
            Text(
              versionInfo.releaseNotes!.trim(),
              style: const TextStyle(
                fontSize: 13,
                color: AppTheme.inkSecondary,
                height: 1.4,
              ),
            ),
          ],
        ],
      ),
      actions: [
        if (!versionInfo.forceUpdate)
          TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Later'),
          ),
        FilledButton(
          style: FilledButton.styleFrom(
            minimumSize: const Size(120, 44),
          ),
          onPressed: () => _openDownloadUrl(context),
          child: const Text('Download APK'),
        ),
      ],
    );
  }
}
