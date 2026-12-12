import 'game_api.dart';

class Policy {
  // ID 정책
  static const int idMinLength = 4;
  static const int idMaxLength = 20;
  static final RegExp idPattern = RegExp(r'^[a-z0-9_]+$');

  // 비밀번호 정책
  static const int passwordMinLength = 8;
  static const int passwordMaxLength = 64;
  static final RegExp passwordPattern = RegExp(r'^\S+$');
  static final RegExp teamPasswordPattern = RegExp(r'^[!-~]+$');

  // 이메일 정책
  static final RegExp emailPattern =
      RegExp(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$');
  static final RegExp teamEmailPattern = RegExp(
      r'^[A-Za-z0-9._+\-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}$');

  // 닉네임 정책
  static const int nicknameMinLength = 2;
  static const int nicknameMaxLength = GameApi.team ? 12 : 30;
  static final RegExp nicknamePattern = RegExp(r'^[a-zA-Z0-9가-힣_\s]+$');
  static final RegExp teamNicknamePattern = RegExp(r'^[A-Za-z0-9가-힣ㄱ-ㅎㅏ-ㅣ]+$');

  // 채팅 메시지 정책
  static const int messageMaxLength = GameApi.team ? 100 : 1000;
  static const int messageMinLength = 1;

  // ID 검증
  static String? validateId(String? value) {
    if (value == null || value.isEmpty) {
      return 'ID를 입력해주세요.';
    }
    if (value.length < idMinLength) {
      return 'ID는 최소 $idMinLength글자 이상이어야 합니다.';
    }
    if (value.length > idMaxLength) {
      return 'ID는 최대 $idMaxLength글자 이하여야 합니다.';
    }
    if (!idPattern.hasMatch(value)) {
      return 'ID는 소문자, 숫자, 언더스코어(_)만 사용 가능합니다.';
    }
    return null;
  }

  // 비밀번호 검증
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
    if (GameApi.team &&
        teamPasswordPattern.firstMatch(value)?.end != value.length) {
      return '비밀번호는 영문, 숫자, 영문 키보드 특수문자만 사용할 수 있어요.';
    }
    if (!GameApi.team && !passwordPattern.hasMatch(value)) {
      return '비밀번호에는 공백을 사용할 수 없습니다.';
    }
    return null;
  }

  // 이메일 검증
  static String? validateEmail(String? value) {
    if (value == null || value.isEmpty) {
      return '이메일을 입력해주세요.';
    }
    if (!GameApi.team) value = value.trim();
    if (GameApi.team && value.length > 100) {
      return '이메일은 최대 100글자까지 입력할 수 있어요.';
    }
    final pattern = GameApi.team ? teamEmailPattern : emailPattern;
    if (pattern.firstMatch(value)?.end != value.length) {
      return '올바른 이메일 형식을 입력해주세요.';
    }
    return null;
  }

  // 닉네임 검증
  static String? validateNickname(String? value) {
    if (value == null || value.isEmpty) {
      return '닉네임을 입력해주세요.';
    }
    if (!GameApi.team) value = value.trim();
    if (value.length < nicknameMinLength) {
      return '닉네임은 최소 $nicknameMinLength글자 이상이어야 합니다.';
    }
    if (value.length > nicknameMaxLength) {
      return '닉네임은 최대 $nicknameMaxLength글자 이하여야 합니다.';
    }
    if (GameApi.team &&
        teamNicknamePattern.firstMatch(value)?.end != value.length) {
      return '닉네임은 한글, 영문, 숫자만 사용할 수 있어요.';
    }
    if (!GameApi.team && !nicknamePattern.hasMatch(value)) {
      return '닉네임은 한글, 영문, 숫자, 언더스코어(_), 공백만 사용 가능합니다.';
    }
    return null;
  }

  // 메시지 검증
  static String? validateMessage(String? value) {
    value = value?.trim();
    if (value == null || value.isEmpty) {
      return '메시지를 입력해주세요.';
    }
    if (value.length < messageMinLength) {
      return '메시지는 최소 $messageMinLength글자 이상이어야 합니다.';
    }
    if (value.runes.length > messageMaxLength) {
      return '메시지는 최대 $messageMaxLength글자 이하여야 합니다.';
    }
    return null;
  }
}
