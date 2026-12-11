class Policy {
  static const int passwordMinLength = 8;
  static const int passwordMaxLength = 64;

  // 이메일 정책
  static final RegExp emailPattern =
      RegExp(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$');

  // 닉네임 정책
  static const int nicknameMinLength = 2;
  static const int nicknameMaxLength = 12;

  static String? validatePassword(String? value) {
    if (value == null || value.isEmpty) {
      return '비밀번호를 입력해주세요.';
    }
    if (value.length < passwordMinLength) {
      return '비밀번호는 최소 $passwordMinLength글자 이상이어야 합니다.';
    }
    if (value.length > passwordMaxLength) {
      return '비밀번호는 최대 $passwordMaxLength글자 이하여야 합니다.';
    }
    return null;
  }

  // 이메일 검증
  static String? validateEmail(String? value) {
    if (value == null || value.isEmpty) {
      return '이메일을 입력해주세요.';
    }
    if (value.length > 100) {
      return '이메일은 최대 100글자까지 입력할 수 있어요.';
    }
    if (!emailPattern.hasMatch(value)) {
      return '올바른 이메일 형식을 입력해주세요.';
    }
    return null;
  }

  // 닉네임 검증
  static String? validateNickname(String? value) {
    if (value == null || value.isEmpty) {
      return '닉네임을 입력해주세요.';
    }
    if (value.length < nicknameMinLength) {
      return '닉네임은 최소 $nicknameMinLength글자 이상이어야 합니다.';
    }
    if (value.length > nicknameMaxLength) {
      return '닉네임은 최대 $nicknameMaxLength글자 이하여야 합니다.';
    }
    return null;
  }

}
