import 'package:flutter/material.dart';

import 'auth_api.dart';
import 'policy.dart';

part 'screens/auth_screen.dart';

const ink = Color(0xff172b25);

void main() => runApp(const GameApp());

class GameApp extends StatelessWidget {
  const GameApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'AI 스무고개',
        theme: ThemeData(
          colorScheme: ColorScheme.fromSeed(seedColor: ink),
          useMaterial3: true,
        ),
        home: const _AuthPage(),
      );
}

class _AuthPage extends StatefulWidget {
  const _AuthPage();

  @override
  State<_AuthPage> createState() => _GameAppState();
}

class _GameAppState extends State<_AuthPage> {
  final api = AuthApi();
  final authForm = GlobalKey<FormState>();
  final email = TextEditingController();
  final password = TextEditingController();
  final nickname = TextEditingController();
  bool signup = false;
  bool loading = true;
  String? error;
  Json? user;

  @override
  void initState() {
    super.initState();
    restore();
  }

  @override
  void dispose() {
    email.dispose();
    password.dispose();
    nickname.dispose();
    super.dispose();
  }

  Future<void> restore() async {
    try {
      if (api.hasSession) user = await api.request('/auth/me');
    } on ApiError catch (e) {
      if (e.status == 401) {
        api.clearToken();
      } else {
        error = e.message;
      }
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> authenticate(bool signup) async {
    if (loading || !(authForm.currentState?.validate() ?? false)) return;
    setState(() {
      loading = true;
      error = null;
    });
    final body = {'email': email.text.trim(), 'password': password.text};
    try {
      if (signup) {
        await api.request('/auth/signup', method: 'POST',
            body: {...body, 'nickname': nickname.text.trim()});
        if (mounted) this.signup = false;
      } else {
        user = await api.login(body);
      }
      if (mounted) password.clear();
    } on ApiError catch (e) {
      error = e.message;
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  void switchForm() => setState(() {
        password.clear();
        authForm.currentState?.reset();
        error = null;
        signup = !signup;
      });

  void logout() => setState(() {
        api.clearToken();
        user = null;
        error = null;
      });

  Widget heading(String title, [String? subtitle]) => Padding(
        padding: const EdgeInsets.only(bottom: 20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title, style: const TextStyle(
                fontSize: 29, fontWeight: FontWeight.bold, color: ink)),
            if (subtitle != null)
              Padding(padding: const EdgeInsets.only(top: 6), child: Text(subtitle)),
          ],
        ),
      );

  Widget panel(Widget child) => Card(
        color: Colors.white,
        elevation: 0,
        child: Padding(padding: const EdgeInsets.all(18), child: child),
      );

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(
          backgroundColor: ink,
          foregroundColor: Colors.white,
          title: const Text('AI 스무고개'),
          bottom: loading
              ? const PreferredSize(
                  preferredSize: Size.fromHeight(3),
                  child: LinearProgressIndicator(minHeight: 3),
                )
              : null,
        ),
        body: SafeArea(
          child: ListView(
            padding: const EdgeInsets.all(20),
            children: [
              if (error != null)
                Center(child: Text(error!, style: TextStyle(
                    color: Theme.of(context).colorScheme.error))),
              if (user == null)
                this.auth(signup)
              else
                Center(
                  child: Column(
                    children: [
                      Text('${user!['nickname']}님, 로그인했습니다.'),
                      TextButton(onPressed: logout, child: const Text('로그아웃')),
                    ],
                  ),
                ),
            ],
          ),
        ),
      );
}