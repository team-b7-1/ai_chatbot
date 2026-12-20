part of '../app.dart';

extension _GameActions on _GameAppState {
  Future<void> openHome({bool replace = false}) async {
    if (user?['role'] == 'admin') {
      await loadMembers(replace: replace);
      return;
    }
    go(Screen.categories, replace: replace);
    availableCategories = await api.categories();
  }

  void resetInput() {
    question.clear();
    pendingId = null;
    pendingQuestion = null;
  }

  void showGame(Json data, {bool fromHistory = false, bool replace = false}) {
    game = data;
    go(
      data['status'] == 'active'
          ? Screen.game
          : fromHistory
              ? Screen.detail
              : Screen.result,
      replace: replace,
    );
  }

  Future<void> loadGame(String id, {bool fromHistory = true}) async {
    final data = api.game(await api.request('/games/$id'));
    resetInput();
    showGame(data, fromHistory: fromHistory);
  }

  Future<void> start(String type) => run(() async {
        final data = await api.request(
          '/games',
          method: 'POST',
          body: {'category': type},
        );
        resetInput();
        showGame(api.game(data));
      });

  Future<void> send() async {
    final content = question.text.trim();
    if (Policy.validateMessage(content) != null || loading) return;
    final gameId = game!['game_id'];
    await run(() async {
      if (pendingQuestion != content || pendingId == null) {
        pendingQuestion = content;
        final random = Random.secure();
        final bytes = List.generate(16, (_) => random.nextInt(256));
        bytes[6] = (bytes[6] & 15) | 64;
        bytes[8] = (bytes[8] & 63) | 128;
        final hex =
            bytes.map((b) => b.toRadixString(16).padLeft(2, '0')).join();
        pendingId = [
          hex.substring(0, 8),
          hex.substring(8, 12),
          hex.substring(12, 16),
          hex.substring(16, 20),
          hex.substring(20)
        ].join('-');
      }
      final data = await api.send(game!, content, pendingId);
      resetInput();
      showGame(data, replace: true);
    });
    // Wait for the input to be enabled again, including after a failed send.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted || loading || screen != Screen.game ||
          game?['game_id'] != gameId) return;
      questionFocus.requestFocus();
      if (error == null && conversation.hasClients) {
        conversation.jumpTo(conversation.position.maxScrollExtent);
      }
    });
  }

  Future<void> quit() async {
    final id = game!['game_id'];
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('게임을 포기할까요?'),
        content: const Text('포기하면 게임이 끝나고 정답이 공개돼요.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('계속하기'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('포기하고 공개'),
          ),
        ],
      ),
    );
    if (confirmed != true ||
        !mounted ||
        screen != Screen.game ||
        game?['game_id'] != id) return;
    await run(() async {
      final result =
          api.game(await api.request('/games/$id/give-up', method: 'POST'));
      showGame({...game!, ...result}, replace: true);
      resetInput();
    });
  }
}
