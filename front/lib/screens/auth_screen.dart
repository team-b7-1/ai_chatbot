part of '../app.dart';

extension _AuthScreen on _GameAppState {
  Widget auth(bool signup) => Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 470),
          child: panel(
            Form(
              key: authForm,
              child: AutofillGroup(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    heading(
                        signup ? '회원가입' : '로그인', '스무 번의 질문으로 숨은 정답을 찾아보세요.'),
                    TextFormField(
                      style: inputTextStyle,
                      controller: email,
                      decoration: const InputDecoration(labelText: '이메일'),
                      keyboardType: TextInputType.emailAddress,
                      autofillHints: const [AutofillHints.email],
                      validator: Policy.validateEmail,
                    ),
                    const SizedBox(height: 14),
                    if (signup) ...[
                      TextFormField(
                        style: inputTextStyle,
                        controller: nickname,
                        decoration: const InputDecoration(labelText: '닉네임'),
                        validator: Policy.validateNickname,
                      ),
                      const SizedBox(height: 14),
                    ],
                    TextFormField(
                      style: inputTextStyle,
                      controller: password,
                      obscureText: true,
                      decoration: const InputDecoration(labelText: '비밀번호'),
                      autofillHints: [
                        signup
                            ? AutofillHints.newPassword
                            : AutofillHints.password,
                      ],
                      validator: signup
                          ? Policy.validatePassword
                          : (value) => value?.isNotEmpty == true
                              ? null
                              : '비밀번호를 입력해 주세요.',
                      onFieldSubmitted: (_) => authenticate(signup),
                    ),
                    const SizedBox(height: 20),
                    FilledButton(
                      onPressed: loading ? null : () => authenticate(signup),
                      child: Text(signup ? '가입하기' : '로그인'),
                    ),
                    if (GameApi.demo && !signup)
                      Wrap(
                        children: [
                          for (final (label, address) in [
                            ('플레이어 데모', 'demo@example.com'),
                            ('관리자 데모', 'admin@example.com'),
                          ])
                            TextButton(
                              onPressed: loading
                                  ? null
                                  : () {
                                      email.text = address;
                                      password.text = 'demo';
                                      authenticate(false);
                                    },
                              child: Text(label),
                            ),
                        ],
                      ),
                    TextButton(
                      onPressed: loading
                          ? null
                          : () => refreshScreen(() {
                                password.clear();
                                error = null;
                                go(signup ? Screen.login : Screen.signup);
                              }),
                      child: Text(signup ? '로그인으로 돌아가기' : '회원가입'),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      );
}
