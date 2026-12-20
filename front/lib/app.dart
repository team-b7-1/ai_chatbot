import 'dart:async';

import 'dart:math';
import 'dart:ui' show FontVariation;

import 'package:flutter/material.dart';

import 'game_api.dart';
import 'policy.dart';
import 'platform_native.dart' if (dart.library.html) 'platform_web.dart' as platform;

part 'actions/auth_actions.dart';
part 'actions/game_actions.dart';
part 'actions/history_actions.dart';
part 'actions/admin_users_actions.dart';
part 'actions/admin_detail_actions.dart';
part 'actions/navigation_actions.dart';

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
  const GameApp({super.key, this.api});

  final GameApi? api;

  @override
  State<GameApp> createState() => _GameAppState();
}

class _GameAppState extends State<GameApp> {
  late final api = widget.api ?? GameApi();
  final authForm = GlobalKey<FormState>();
  final email = TextEditingController();
  final password = TextEditingController();
  final nickname = TextEditingController();
  final question = TextEditingController();
  final questionFocus = FocusNode();
  final conversation = ScrollController();
  Json? user;
  Json? game;
  Json? selectedUser;
  Json stats = {};
  HistoryFilter historyFilter = HistoryFilter.all;
  List<Json> games = [], users = [], logs = [];
  LogPosition? nextLogPosition;
  List<Json> availableCategories = [];
  Screen screen = Screen.login;
  bool loading = true;
  String? error;
  int? errorStatus;
  String? pendingId;
  String? pendingQuestion;
  StreamSubscription<Object?>? browserNavigation;
  Uri? pendingLocation;
  bool restoringLocation = false;

  @override
  void initState() {
    super.initState();
    browserNavigation = platform.navigationChanges.listen((_) {
      pendingLocation = Uri.base;
      this.restorePendingLocation();
    });
    this.restore();
  }

  @override
  void dispose() {
    browserNavigation?.cancel();
    for (final controller in [email, password, nickname, question]) {
      controller.dispose();
    }
    conversation.dispose();
    questionFocus.dispose();
    super.dispose();
  }

  void go(Screen next, {bool replace = false}) {
    screen = next;
    if (!restoringLocation && pendingLocation == null) {
      this.writeLocation(replace: replace);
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
      if (e.status == 401 && user != null) {
        api.clearToken();
        user = null;
        password.clear();
        go(Screen.login, replace: true);
      }
    } finally {
      if (mounted) {
        setState(() => loading = false);
        this.restorePendingLocation();
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final active = user != null;
    final isAdmin = user?['role'] == 'admin';
    final toolbarButtonStyle = IconButton.styleFrom(
      foregroundColor: Colors.white,
      disabledForegroundColor: Colors.white70,
    );
    return Scaffold(
      appBar: AppBar(
        backgroundColor: ink,
        foregroundColor: Colors.white,
        title: Text(
          isAdmin
              ? (GameApi.demo ? '관리자 · 데모' : 'AI 스무고개 · 관리자')
              : (GameApi.demo ? 'AI 스무고개 · 데모' : 'AI 스무고개'),
          style: const TextStyle(fontWeight: FontWeight.bold),
        ),
        actions: active
            ? [
                if (!isAdmin) ...[
                  IconButton(
                    style: toolbarButtonStyle,
                    tooltip: '새 게임',
                    onPressed:
                        loading ? null : () => run(() => this.openHome()),
                    icon: const Icon(Icons.add_circle_outline),
                  ),
                  IconButton(
                    style: toolbarButtonStyle,
                    tooltip: '내 기록',
                    onPressed: loading ? null : this.history,
                    icon: const Icon(Icons.history),
                  ),
                ] else
                  IconButton(
                    style: toolbarButtonStyle,
                    tooltip: '사용자 목록',
                    onPressed: loading ? null : this.members,
                    icon: const Icon(Icons.admin_panel_settings_outlined),
                  ),
                IconButton(
                  style: toolbarButtonStyle,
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
                            nextLogPosition = null;
                            stats = {};
                            historyFilter = HistoryFilter.all;
                            this.resetInput();
                            go(Screen.login, replace: true);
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
                                  () => this.loadGame(
                                    game!['game_id'] as String,
                                    fromHistory: false,
                                  ),
                                ),
                                child: const Text('새로고침'),
                              )
                            : screen == Screen.game &&
                                    [0, 502, 504].contains(errorStatus)
                                ? TextButton(
                                    onPressed: loading ? null : this.send,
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

const inputTextStyle = TextStyle(
  fontFamily: 'NotoSansKR',
  fontVariations: [FontVariation('wght', 400)],
);

Widget buildGameApp() => MaterialApp(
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
    );
