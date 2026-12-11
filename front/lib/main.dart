import 'dart:html' as web;
import 'dart:math';

import 'package:flutter/material.dart';

import 'game_api.dart';
import 'policy.dart';

part 'screens/auth_screen.dart';
part 'screens/category_screen.dart';
part 'screens/game_board_screen.dart';
part 'screens/result_screen.dart';
part 'screens/history_screen.dart';
part 'screens/conversation_screen.dart';
part 'screens/admin_users_screen.dart';
part 'screens/admin_user_detail_screen.dart';

const ink = Color(0xff172b25);
const green = Color(0xff215745);
const canvas = Color(0xfff4f6ef);
const pale = Color(0xffe3ede3);

void main() => runApp(
      MaterialApp(
        title: 'AI 스무고개',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          useMaterial3: true,
          colorScheme: ColorScheme.fromSeed(seedColor: green, primary: green),
          scaffoldBackgroundColor: canvas,
          inputDecorationTheme: const InputDecorationTheme(
            border: OutlineInputBorder(),
          ),
        ),
        home: const GameApp(),
      ),
    );

String category(dynamic value) => value is Map
    ? (value['name'] ?? value['code']).toString()
    : switch (value) {
        'animal' => '동물',
        'food' => '음식',
        _ => value.toString()
      };
String outcome(dynamic value) => switch (value) {
      'success' => '성공',
      'failure' => '실패',
      'give_up' => '포기',
      _ => '진행 중',
    };
String dateLabel(dynamic value) {
  final date = DateTime.tryParse(value?.toString() ?? '')?.toLocal();
  if (date == null) return '진행 중';
  return '${date.month}월 ${date.day}일 ${date.hour}:${date.minute.toString().padLeft(2, '0')}';
}

enum Screen {
  login,
  signup,
  categories,
  game,
  result,
  history,
  detail,
  users,
  logs,
  adminDetail,
}

class GameApp extends StatefulWidget {
  const GameApp({super.key});

  @override
  State<GameApp> createState() => _GameAppState();
}

class _GameAppState extends State<GameApp> {
  final api = GameApi();
  final authForm = GlobalKey<FormState>();
  final email = TextEditingController();
  final password = TextEditingController();
  final nickname = TextEditingController();
  final question = TextEditingController();
  final conversation = ScrollController();
  Json? user;
  Json? game;
  Json? selectedUser;
  Json stats = {};
  List<Json> games = [], users = [], logs = [];
  List<Json> availableCategories = [];
  Screen screen = Screen.login;
  bool loading = true;
  String? error;
  int? errorStatus;
  String? pendingId;
  String? pendingQuestion;

  @override
  void initState() {
    super.initState();
    restore();
  }

  @override
  void dispose() {
    for (final controller in [email, password, nickname, question]) {
      controller.dispose();
    }
    conversation.dispose();
    super.dispose();
  }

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

  Future<void> restore() async {
    try {
      user = await api.request('/auth/me');
      await openHome();
    } on ApiError catch (e) {
      if (e.status == 401) {
        api.clearToken();
        user = null;
        screen = Screen.login;
      }
      if (e.status != 401) error = e.message;
    } finally {
      if (mounted) setState(() => loading = false);
    }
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

  void go(Screen next) {
    screen = next;
    if (![Screen.game, Screen.result, Screen.detail].contains(next)) {
      setGameUrl();
    }
  }

  Future<void> run(Future<void> Function() action) async {
    if (loading) return;
    setState(() {
      loading = true;
      error = null;
      errorStatus = null;
    });
    try {
      await action();
    } on ApiError catch (e) {
      error = e.message;
      errorStatus = e.status;
      if (e.requestId != null) error = '${e.message} (요청 ID: ${e.requestId})';
      if (e.status == 401 && user != null) {
        api.clearToken();
        user = null;
        password.clear();
        screen = Screen.login;
      }
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> authenticate(bool signup) async {
    if (!(authForm.currentState?.validate() ?? false)) return;
    await run(() async {
      final body = {'email': email.text.trim(), 'password': password.text};
      if (signup) {
        await api.request(
          '/auth/signup',
          method: 'POST',
          body: {...body, 'nickname': nickname.text.trim()},
        );
        password.clear();
        go(Screen.login);
      } else {
        user = await api.login(body);
        password.clear();
        await openHome();
      }
    });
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

  Future<void> history() => run(() async {
        final (listed, totals) = await (
          api.listing('/games', 'games'),
          api.request('/games/stats')
        ).wait;
        games = listed.map(api.game).toList();
        stats = GameApi.team
            ? {
                ...totals,
                'failure': totals['failed'],
                'give_up': totals['given_up']
              }
            : totals;
        go(Screen.history);
      });

  Future<void> members() => run(() async {
        users = await api.listing('/admin/users', 'users', paged: false);
        go(Screen.users);
      });

  Future<void> records(Json member) => run(() async {
        final id = (member[GameApi.team ? 'id' : 'user_id']).toString();
        final data = await Future.wait([
          api.listing(
              GameApi.team
                  ? '/admin/games?user_id=$id'
                  : '/admin/users/$id/games',
              'games'),
          api.listing('/admin/logs?user_id=$id', 'logs'),
        ]);
        selectedUser = member;
        games = data[0].map(api.game).toList();
        logs = data[1];
        go(Screen.logs);
      });

  @override
  Widget build(BuildContext context) {
    final active = user != null;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: ink,
        foregroundColor: Colors.white,
        title: const Text(
          GameApi.demo ? 'AI 스무고개 · 데모' : 'AI 스무고개',
          style: TextStyle(fontWeight: FontWeight.bold),
        ),
        actions: active
            ? [
                IconButton(
                  tooltip: '새 게임',
                  onPressed: loading
                      ? null
                      : () => setState(() {
                            error = null;
                            go(Screen.categories);
                          }),
                  icon: const Icon(Icons.add_circle_outline),
                ),
                IconButton(
                  tooltip: '내 기록',
                  onPressed: loading ? null : history,
                  icon: const Icon(Icons.history),
                ),
                if (user!['role'] == 'admin')
                  IconButton(
                    tooltip: '관리자',
                    onPressed: loading ? null : members,
                    icon: const Icon(Icons.admin_panel_settings_outlined),
                  ),
                IconButton(
                  tooltip: '로그아웃',
                  onPressed: loading
                      ? null
                      : () => run(() async {
                            await api.logout();
                            user = null;
                            game = null;
                            selectedUser = null;
                            games = [];
                            users = [];
                            logs = [];
                            stats = {};
                            resetInput();
                            go(Screen.login);
                          }),
                  icon: const Icon(Icons.logout),
                ),
                const SizedBox(width: 8),
              ]
            : null,
        bottom: loading
            ? const PreferredSize(
                preferredSize: Size.fromHeight(3),
                child: LinearProgressIndicator(minHeight: 3),
              )
            : null,
      ),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1120),
            child: Column(
              children: [
                if (error != null)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                    child: Material(
                      borderRadius: BorderRadius.circular(12),
                      color: const Color(0xfffce9e1),
                      child: ListTile(
                        title: Text(
                          error!,
                          style: const TextStyle(color: Color(0xff873126)),
                        ),
                        trailing: screen == Screen.game && errorStatus == 409
                            ? TextButton(
                                onPressed: () => run(
                                  () => loadGame(
                                    game!['game_id'] as String,
                                    fromHistory: false,
                                  ),
                                ),
                                child: const Text('새로고침'),
                              )
                            : screen == Screen.game &&
                                    [0, 502, 504].contains(errorStatus)
                                ? TextButton(
                                    onPressed: loading ? null : send,
                                    child: const Text('다시 시도'),
                                  )
                                : null,
                      ),
                    ),
                  ),
                Expanded(
                  child: screen == Screen.game
                      ? this.gameBoard()
                      : ListView(
                          padding: const EdgeInsets.all(20),
                          children: [page()],
                        ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget page() => switch (screen) {
        Screen.login => this.auth(false),
        Screen.signup => this.auth(true),
        Screen.categories => this.categories(),
        Screen.game => const SizedBox.shrink(),
        Screen.result => this.result(),
        Screen.history => this.historyPage(),
        Screen.detail => this.detailPage(),
        Screen.adminDetail => this.detailPage(),
        Screen.users => this.usersPage(),
        Screen.logs => this.logsPage(),
      };

  Widget heading(String title, [String? subtitle]) => Padding(
        padding: const EdgeInsets.only(bottom: 20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: const TextStyle(
                fontSize: 29,
                fontWeight: FontWeight.bold,
                color: ink,
              ),
            ),
            if (subtitle != null)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text(subtitle),
              ),
          ],
        ),
      );

  Widget panel(Widget child, {Color color = Colors.white}) => Card(
        color: color,
        elevation: 0,
        margin: const EdgeInsets.only(bottom: 12),
        child: Padding(padding: const EdgeInsets.all(18), child: child),
      );

  void refreshScreen(VoidCallback update) => setState(update);

  Widget gameSummary(Json data) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '${category(data['category'])} · ${outcome(data['status'])}',
            style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
          ),
          Text(
            '${dateLabel(data['ended_at'])} · 질문 ${data['used_count']} / ${data['max_count']}',
          ),
          if (data['answer'] != null) Text('정답  ${data['answer']}'),
        ],
      );
}
