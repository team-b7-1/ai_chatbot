part of '../main.dart';

extension _CategoryScreen on _GameAppState {
  Widget categories() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          heading(
            '어떤 주제로 시작할까요?',
            '${user?['nickname'] ?? ''}님, 카테고리를 고르고 숨은 정답을 맞혀 보세요.',
          ),
          LayoutBuilder(
            builder: (context, constraints) => Wrap(
              spacing: 16,
              children: [
                for (final item in availableCategories)
                  SizedBox(
                    width: constraints.maxWidth >= 650
                        ? (constraints.maxWidth - 16) / 2
                        : constraints.maxWidth,
                    child: panel(
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          heading(
                              category(item), item['description'] as String?),
                          FilledButton(
                            onPressed: loading
                                ? null
                                : () => start(item['code'] as String),
                            child: Text('${category(item)}로 시작'),
                          ),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ],
      );
}
