from fastapi import APIRouter, Request, Depends, Query
from pydantic import BaseModel, Field, field_validator
import json
import logging
from time import monotonic
from typing import Literal, Optional

from .team_store import LIMIT, database, current_user, admin, now, fail
from .team_ai import answer_turn, AIError, AITimeoutError

router = APIRouter(prefix='/api')
logger = logging.getLogger(__name__)


class MessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=100)

    @field_validator('content', mode='before')
    @classmethod
    def trim_content(cls, v: str) -> str:
        return v.strip() if isinstance(v, str) else v


class GameCreateRequest(BaseModel):
    category: str


class CategoryItem(BaseModel):
    code: str
    name: str
    description: str


def serialize_message(row) -> dict:
    return {
        'seq': row['seq'],
        'content': row['content'],
        'kind': row['kind'],
        'reply': row['reply'],
        'created_at': row['created_at']
    }


def serialize_game(row, include_messages: bool = False, is_admin: bool = False) -> dict:
    result = {
        'id': row['id'],
        'category': {'code': row['category_code'], 'name': row['category_name']},
        'status': row['status'],
        'used_count': row['used_count'],
        'max_count': row['max_count'],
        'remaining_count': row['max_count'] - row['used_count'],
        'answer': row['word'] if row['status'] != 'in_progress' else None,
        'started_at': row['started_at'],
        'ended_at': row['ended_at']
    }
    if is_admin and row['status'] == 'in_progress':
        result['answer'] = row['word']
    if include_messages:
        result['messages'] = []
    if is_admin and 'user_id' in row.keys():
        result['user'] = {'id': row['user_id'], 'nickname': row['user_nickname']}
    return result


@router.get('/categories')
def get_categories(user: dict = Depends(current_user)):
    with database(write=False) as db:
        cursor = db.cursor()
        cursor.execute('SELECT code, name, description FROM categories ORDER BY id')
        rows = cursor.fetchall()
        return [CategoryItem(code=row['code'], name=row['name'], description=row['description']).__dict__ for row in rows]


@router.post('/games', status_code=201)
def create_game(req: GameCreateRequest, request: Request, user: dict = Depends(current_user)):
    with database(write=True) as db:
        word = db.execute("""
            SELECT w.id, w.category_id FROM words w JOIN categories c ON w.category_id = c.id
            WHERE c.code = ? AND w.is_active = 1 ORDER BY RANDOM() LIMIT 1
        """, (req.category,)).fetchone()
        if word is None:
            fail(400, "VALIDATION_ERROR", "이 카테고리에서 단어를 선택할 수 없습니다.")
        game_id = db.execute("""
            INSERT INTO games(user_id, category_id, word_id, status, max_count, started_at)
            VALUES (?, ?, ?, 'in_progress', ?, ?)
        """, (user["id"], word["category_id"], word["id"], LIMIT, now())).lastrowid
        result = serialize_game(_game_for_owner(db, game_id, user["id"]))
    logger.info("game_started request_id=%s user_id=%s game_id=%s",
                request.state.request_id, user["id"], game_id)
    return result


def _game_for_owner(db, game_id, user_id):
    row = db.execute("""
        SELECT g.*, c.code AS category_code, c.name AS category_name, w.word, w.aliases
        FROM games g
        JOIN categories c ON g.category_id = c.id
        JOIN words w ON g.word_id = w.id
        WHERE g.id = ? AND g.user_id = ?
    """, (game_id, user_id)).fetchone()
    if row is None:
        fail(404, "NOT_FOUND", "게임이 없습니다.")
    return row


def _replay(db, game, key):
    if not key:
        return None
    message = db.execute("""
        SELECT seq, content, kind, reply, created_at FROM game_messages
        WHERE game_id = ? AND idempotency_key = ?
    """, (game["id"], key)).fetchone()
    if message is not None:
        return {"message": serialize_message(message), "game": serialize_game(game)}
    return None


def _ai_log(db, request_id, user_id, game_id, status, latency_ms, *, code=None, result=None):
    result = result or {}
    db.execute("""
        INSERT INTO ai_call_logs
        (request_id, user_id, game_id, model, status, latency_ms, error_code, intent,
         confidence, reason, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (request_id, user_id, game_id, result.get("model"), status, latency_ms,
          code, result.get("intent"), result.get("confidence"), result.get("reason"), now()))


@router.post('/games/{game_id}/messages')
def post_message(game_id: int, req: MessageRequest, request: Request, user: dict = Depends(current_user)):
    key = request.headers.get("Idempotency-Key")
    request_id = request.state.request_id
    user_id = user["id"]
    context = (request_id, user_id, game_id)

    def event(name):
        logger.info("%s request_id=%s user_id=%s game_id=%s", name, *context)

    event("request_received")
    with database() as db:
        game = _game_for_owner(db, game_id, user_id)
        replay = _replay(db, game, key)
        if replay is not None:
            return replay
        if game["status"] != "in_progress":
            fail(409, "GAME_ENDED", "이미 끝난 게임입니다.")
        history = [dict(row) for row in db.execute("""
            SELECT content, reply FROM game_messages WHERE game_id = ? ORDER BY seq
        """, (game_id,))]

    started = monotonic()
    event("ai_call_start")
    try:
        result = answer_turn(
            category=game["category_name"], answer=game["word"],
            aliases=json.loads(game["aliases"]), history=history,
            user_input=req.content, request_id=request_id,
        )
    except (AITimeoutError, AIError) as exc:
        timeout = isinstance(exc, AITimeoutError)
        code = "AI_TIMEOUT" if timeout else "AI_ERROR"
        event("ai_call_fail")
        with database(write=True) as db:
            _ai_log(db, *context, "timeout" if timeout else "error",
                    round((monotonic() - started) * 1000), code=code)
        fail(504 if timeout else 502, code,
             "AI 응답 시간이 초과됐어요." if timeout else "AI 호출에 실패했어요.")

    event("ai_call_success")
    conflict = None
    ended = False
    with database(write=True) as db:
        current = _game_for_owner(db, game_id, user_id)
        _ai_log(db, *context, "success", result["latency_ms"], result=result)
        replay = _replay(db, current, key)
        if replay is not None:
            return replay
        if current["status"] != "in_progress":
            conflict = "이미 끝난 게임입니다."
        elif current["used_count"] != game["used_count"]:
            conflict = "게임 상태가 바뀌었습니다. 최신 기록을 확인해 주세요."
        else:
            seq = current["used_count"] + 1
            correct = result["intent"] == "guess" and result["is_correct"]
            status = "success" if correct else "failed" if seq == current["max_count"] else "in_progress"
            reply = "CORRECT" if correct else "NO" if result["intent"] == "guess" else result["reply"]
            created = now()
            ended = status != "in_progress"
            db.execute("""
                INSERT INTO game_messages (game_id, seq, content, kind, reply, idempotency_key, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (game_id, seq, req.content, result["intent"], reply, key, created))
            db.execute("UPDATE games SET status=?, used_count=?, ended_at=? WHERE id=?",
                       (status, seq, created if ended else None, game_id))
            response = {
                "message": serialize_message({"seq": seq, "content": req.content,
                                              "kind": result["intent"], "reply": reply, "created_at": created}),
                "game": serialize_game(_game_for_owner(db, game_id, user_id)),
            }
    if conflict is not None:
        fail(409, "GAME_ENDED" if current["status"] != "in_progress" else "GAME_CHANGED", conflict)
    event("db_save_success")
    if ended:
        event("game_ended")
    return response


@router.post('/games/{game_id}/give-up')
def give_up(game_id: int, request: Request, user: dict = Depends(current_user)):
    with database(write=True) as db:
        game = _game_for_owner(db, game_id, user["id"])
        if game["status"] != "in_progress":
            fail(409, "GAME_ENDED", "이미 끝난 게임입니다.")
        db.execute("UPDATE games SET status='given_up', ended_at=? WHERE id=?", (now(), game_id))
        result = serialize_game(_game_for_owner(db, game_id, user["id"]))
    logger.info("game_ended request_id=%s user_id=%s game_id=%s",
                request.state.request_id, user["id"], game_id)
    return result


@router.get('/games/{game_id:int}')
def get_game(game_id: int, user: dict = Depends(current_user)):
    with database(write=False) as db:
        cursor = db.cursor()

        cursor.execute('''
            SELECT g.id, g.status, g.used_count, g.started_at, g.ended_at,
                   c.code AS category_code, c.name AS category_name,
                   w.word
            FROM games g
            JOIN categories c ON g.category_id = c.id
            JOIN words w ON g.word_id = w.id
            WHERE g.id = ? AND g.user_id = ?
        ''', (game_id, user['id']))
        game = cursor.fetchone()

        if not game:
            return fail(404, 'NOT_FOUND', '게임이 없습니다.')

        result = {
            'id': game['id'],
            'category': {'code': game['category_code'], 'name': game['category_name']},
            'status': game['status'],
            'used_count': game['used_count'],
            'max_count': 20,
            'remaining_count': 20 - game['used_count'],
            'answer': game['word'] if game['status'] != 'in_progress' else None,
            'started_at': game['started_at'],
            'ended_at': game['ended_at'],
            'messages': []
        }

        cursor.execute('SELECT seq, content, kind, reply, created_at FROM game_messages WHERE game_id = ? ORDER BY seq', (game_id,))
        for row in cursor.fetchall():
            result['messages'].append(serialize_message(row))

        return result


@router.get('/games')
def list_games(
    user: dict = Depends(current_user),
    status: Literal["success", "failed", "given_up", "in_progress"] | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    with database(write=False) as db:
        cursor = db.cursor()

        where = 'WHERE g.user_id = ?'
        params = [user['id']]
        if status:
            where += ' AND g.status = ?'
            params.append(status)

        cursor.execute(f'SELECT COUNT(*) as cnt FROM games g {where}', params)
        total = cursor.fetchone()['cnt']

        cursor.execute(f'''
            SELECT g.id, g.status, g.used_count, g.max_count, g.started_at, g.ended_at,
                   c.code AS category_code, c.name AS category_name,
                   w.word
            FROM games g
            JOIN categories c ON g.category_id = c.id
            JOIN words w ON g.word_id = w.id
            {where}
            ORDER BY g.started_at DESC, g.id DESC
            LIMIT ? OFFSET ?
        ''', params + [limit, offset])

        items = []
        for row in cursor.fetchall():
            item = {
                'id': row['id'],
                'category': {'code': row['category_code'], 'name': row['category_name']},
                'status': row['status'],
                'used_count': row['used_count'],
                'max_count': row['max_count'],
                'answer': row['word'] if row['status'] != 'in_progress' else None,
                'started_at': row['started_at'],
                'ended_at': row['ended_at']
            }
            items.append(item)

        return {'total': total, 'limit': limit, 'offset': offset, 'items': items}


@router.get('/games/stats', include_in_schema=False)
@router.get('/me/stats')
def get_stats(user: dict = Depends(current_user)):
    with database(write=False) as db:
        cursor = db.cursor()

        cursor.execute('''
            SELECT COUNT(*) as total,
                   SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as success,
                   SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
                   SUM(CASE WHEN status = 'given_up' THEN 1 ELSE 0 END) as given_up,
                   SUM(CASE WHEN status = 'in_progress' THEN 1 ELSE 0 END) as in_progress
            FROM games WHERE user_id = ?
        ''', (user['id'],))

        row = cursor.fetchone()
        total = row['total'] or 0
        success = row['success'] or 0
        failed = row['failed'] or 0
        given_up = row['given_up'] or 0
        in_progress = row['in_progress'] or 0

        ended = success + failed + given_up
        success_rate = (success / ended) if ended > 0 else 0

        return {
            'total': total,
            'success': success,
            'failed': failed,
            'given_up': given_up,
            'in_progress': in_progress,
            'success_rate': round(success_rate, 2)
        }


@router.get('/admin/users', dependencies=[Depends(admin)])
def admin_list_users():
    with database() as db:
        items = [dict(row) for row in db.execute("""
            SELECT u.id, u.email, u.nickname, u.role, u.created_at, COUNT(g.id) AS game_count
            FROM users u LEFT JOIN games g ON u.id = g.user_id
            GROUP BY u.id ORDER BY u.created_at DESC, u.id DESC
        """)]
        return {"total": len(items), "items": items}


@router.get('/admin/games', dependencies=[Depends(admin)])
def admin_list_games(user_id: Optional[int] = Query(None), status: Optional[str] = Query(None), limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    with database(write=False) as db:
        cursor = db.cursor()

        where = 'WHERE 1=1'
        params = []
        if user_id:
            where += ' AND g.user_id = ?'
            params.append(user_id)
        if status:
            where += ' AND g.status = ?'
            params.append(status)

        cursor.execute(f'SELECT COUNT(*) as cnt FROM games g {where}', params)
        total = cursor.fetchone()['cnt']

        cursor.execute(f'''
            SELECT g.id, g.status, g.used_count, g.started_at, g.ended_at,
                   c.code AS category_code, c.name AS category_name,
                   w.word, u.id as user_id, u.nickname as user_nickname
            FROM games g
            JOIN categories c ON g.category_id = c.id
            JOIN words w ON g.word_id = w.id
            JOIN users u ON g.user_id = u.id
            {where}
            ORDER BY g.started_at DESC, g.id DESC
            LIMIT ? OFFSET ?
        ''', params + [limit, offset])

        items = []
        for row in cursor.fetchall():
            item = {
                'id': row['id'],
                'category': {'code': row['category_code'], 'name': row['category_name']},
                'status': row['status'],
                'used_count': row['used_count'],
                'max_count': 20,
                'answer': row['word'],
                'started_at': row['started_at'],
                'ended_at': row['ended_at'],
                'user': {'id': row['user_id'], 'nickname': row['user_nickname']}
            }
            items.append(item)

        return {'total': total, 'items': items}


@router.get('/admin/games/{game_id}', dependencies=[Depends(admin)])
def admin_get_game(game_id: int):
    with database(write=False) as db:
        cursor = db.cursor()

        cursor.execute('''
            SELECT g.id, g.status, g.used_count, g.started_at, g.ended_at,
                   c.code AS category_code, c.name AS category_name,
                   w.word, u.id as user_id, u.nickname as user_nickname
            FROM games g
            JOIN categories c ON g.category_id = c.id
            JOIN words w ON g.word_id = w.id
            JOIN users u ON g.user_id = u.id
            WHERE g.id = ?
        ''', (game_id,))
        game = cursor.fetchone()

        if not game:
            return fail(404, 'NOT_FOUND', '게임이 없습니다.')

        result = {
            'id': game['id'],
            'category': {'code': game['category_code'], 'name': game['category_name']},
            'status': game['status'],
            'used_count': game['used_count'],
            'max_count': 20,
            'remaining_count': 20 - game['used_count'],
            'answer': game['word'],
            'started_at': game['started_at'],
            'ended_at': game['ended_at'],
            'user': {'id': game['user_id'], 'nickname': game['user_nickname']},
            'messages': []
        }

        cursor.execute('SELECT seq, content, kind, reply, created_at FROM game_messages WHERE game_id = ? ORDER BY seq', (game_id,))
        for row in cursor.fetchall():
            result['messages'].append(serialize_message(row))

        return result


@router.get('/admin/logs', dependencies=[Depends(admin)])
def admin_list_logs(
    user_id: Optional[int] = Query(None),
    game_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=100),
    before: Optional[str] = Query(None, pattern=r'^[0-9]{4}-[0-9]{2}-[0-9]{2}:[1-9][0-9]{0,18}$'),
    offset: Optional[int] = Query(None, ge=0),
):
    if before is not None and offset is not None:
        fail(400, 'INVALID_CURSOR', 'before와 offset을 함께 사용할 수 없습니다.')

    where = 'WHERE 1=1'
    params = []
    for column, value in (('user_id', user_id), ('game_id', game_id), ('status', status)):
        if value is not None:
            where += f' AND {column} = ?'
            params.append(value)

    with database() as db:
        if before is not None:
            # SQLite uses its immutable log ID in place of a JSONL line number.
            day, log_id = before.split(':')
            anchor = db.execute(
                'SELECT created_at, id FROM ai_call_logs WHERE id = ?', (log_id,)
            ).fetchone()
            if anchor is None or anchor['created_at'][:10] != day:
                fail(400, 'INVALID_CURSOR', '유효하지 않은 로그 커서입니다.')
            where += ' AND (created_at, id) < (?, ?)'
            params.extend(anchor)

        query = f'''
            SELECT id, request_id, user_id, game_id, model, status, latency_ms,
                   error_code, intent, confidence, reason, created_at
            FROM ai_call_logs {where}
            ORDER BY created_at DESC, id DESC
        '''
        # Older clients explicitly send offset, including on the first page.
        if offset is not None:
            total = db.execute(f'SELECT COUNT(*) FROM ai_call_logs {where}', params).fetchone()[0]
            rows = db.execute(query + ' LIMIT ? OFFSET ?', [*params, limit, offset]).fetchall()
            page = {'total': total}
        else:
            rows = db.execute(query + ' LIMIT ?', [*params, limit + 1]).fetchall()
            next_cursor = None
            if len(rows) > limit:
                rows.pop()
                last = rows[-1]
                next_cursor = f"{last['created_at'][:10]}:{last['id']}"
            page = {'limit': limit, 'next_cursor': next_cursor}

        page['items'] = [{key: row[key] for key in row.keys() if key != 'id'} for row in rows]
        return page
