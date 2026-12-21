part of '../app.dart';

extension _GameBoardScreen on _GameAppState {
  Widget gameBoard() => LayoutBuilder(
        builder: (context, bounds) {
          final data = game!;
          final used = data['used_count'] as int;
          final max = data['max_count'] as int;
          final remaining = data['remaining_count'] as int? ?? max - used;
          final turns = rows(data, 'questions');
          final wide = bounds.maxWidth >= 720;
          final info = panel(
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        category(data['category']),
                        style: const TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ),
                    TextButton(
                      onPressed: loading ? null : quit,
                      child: const Text('포기하기'),
                    ),
                  ],
                ),
                Text(
                  '남은 질문 $remaining / $max',
                  style: const TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.bold,
                    color: green,
                  ),
                ),
                const SizedBox(height: 8),
                LinearProgressIndicator(
                  value: remaining / max,
                  backgroundColor: pale,
                  minHeight: 6,
                ),
              ],
            ),
          );
          final messages = Column(
            children: [
              Expanded(
                child: turns.isEmpty
                    ? const Center(
                        child: Padding(
                          padding: EdgeInsets.all(12),
                          child: Text('예·아니오로 답할 수 있는 첫 질문을 해 보세요.'),
                        ),
                      )
                    : ListView.builder(
                        controller: conversation,
                        itemCount: turns.length,
                        itemBuilder: (context, i) {
                          final row = turns[i];
                          return Padding(
                            padding: const EdgeInsets.only(bottom: 10),
                            child: Column(
                              children: [
                                Align(
                                  alignment: Alignment.centerRight,
                                  child: panel(
                                    Text(row['question'] as String),
                                    color: pale,
                                  ),
                                ),
                                Align(
                                  alignment: Alignment.centerLeft,
                                  child: panel(Text('AI · ${row['reply']}')),
                                ),
                              ],
                            ),
                          );
                        },
                      ),
              ),
              Material(
                color: Colors.white,
                borderRadius: BorderRadius.circular(14),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: TextField(
                              style: inputTextStyle,
                              controller: question,
                              focusNode: questionFocus,
                              enabled: !loading,
                              textInputAction: TextInputAction.send,
                              decoration: const InputDecoration(
                                hintText: '질문이나 정답을 입력하세요',
                                counterText: '',
                              ),
                              onChanged: (_) => refreshScreen(() {}),
                              onSubmitted: (_) => send(),
                            ),
                          ),
                          const SizedBox(width: 8),
                          FilledButton(
                            onPressed: loading ||
                                    Policy.validateMessage(question.text) !=
                                        null
                                ? null
                                : send,
                            child: const Text('보내기'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      if (question.text.trim().runes.length >
                          Policy.messageMaxLength)
                        Text(Policy.validateMessage(question.text)!),
                      const Text('답변할 수 없는 질문과 정답 추측도 1회를 사용해요.'),
                    ],
                  ),
                ),
              ),
            ],
          );
          return Padding(
            padding: const EdgeInsets.all(14),
            child: wide
                ? Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      SizedBox(width: 255, child: info),
                      const SizedBox(width: 16),
                      Expanded(child: messages),
                    ],
                  )
                : Column(
                    children: [
                      info,
                      Expanded(child: messages),
                    ],
                  ),
          );
        },
      );
}
