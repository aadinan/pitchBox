import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/routing/app_router.dart';
import 'core/theme/app_theme.dart';
import 'ui/providers/app_providers.dart';

/// Root widget connecting GoRouter, Material 3 SaaS theme, and AppLifecycle sync hooks.
class BoxMyPitchCaretakerApp extends ConsumerStatefulWidget {
  const BoxMyPitchCaretakerApp({super.key});

  @override
  ConsumerState<BoxMyPitchCaretakerApp> createState() =>
      _BoxMyPitchCaretakerAppState();
}

class _BoxMyPitchCaretakerAppState
    extends ConsumerState<BoxMyPitchCaretakerApp> with WidgetsBindingObserver {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      ref.read(syncCoordinatorProvider.notifier).onAppResumed();
    }
  }

  @override
  Widget build(BuildContext context) {
    // Ensure SyncCoordinator stays alive for the duration of the app.
    ref.watch(syncCoordinatorProvider);
    final router = ref.watch(appRouterProvider);

    return MaterialApp.router(
      title: 'BoxMyPitch Caretaker',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      routerConfig: router,
    );
  }
}
