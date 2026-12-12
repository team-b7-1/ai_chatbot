part of '../app.dart';

extension _GameActions on _GameAppState {
  void setGameUrl([String? id]) {
    final uri = Uri.base;
    final query = Map<String, String>.of(uri.queryParameters);
    if (id == null) {
      query.remove('game');
    } else {
      query['game'] = id;
    }
    web.window.history.replaceState(
      null,
      '',
      uri.replace(queryParameters: query).toString(),
    );
  }

  Future<void> openHome() async {
    screen = Screen.categories;
    availableCategories = await api.categories();
    final saved = Uri.base.queryParameters['game'];
    final pattern = GameApi.team ? r'^[1-9][0-9]*$' : r'^[a-f0-9]{32}$';
    if (saved != null && RegExp(pattern).hasMatch(saved)) {
      await loadGame(saved, fromHistory: false);
    } else {
      setGameUrl();
    }
  }

  void resetInput() {
    question.clear();
    pendingId = null;
    pendingQuestion = null;
  }

  void showGame(Json data, {bool fromHistory = false}) {
    game = data;
    setGameUrl(data['game_id'] as String);
    screen = data['status'] == 'active'
        ? Screen.game
        : fromHistory
            ? Screen.detail
            : Screen.result;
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
    if (content.isEmpty || content.length > Policy.messageMaxLength || loading)
      return;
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
      showGame(data);
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted && conversation.hasClients) {
          conversation.jumpTo(conversation.position.maxScrollExtent);
        }
      });
    });
  }

  Future<void> quit() async {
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
    if (confirmed != true || !mounted) return;
    await run(() async {
      final id = game!['game_id'];
      final result =
          api.game(await api.request('/games/$id/give-up', method: 'POST'));
      showGame({...game!, ...result});
      resetInput();
    });
  }
}
