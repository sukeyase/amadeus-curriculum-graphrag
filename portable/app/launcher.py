"""Amadeus Windows portable launcher. All mutable state belongs to this copy."""
import argparse
import json
import msvcrt
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'neo4j'
LOCAL = ROOT / '.local'
JAVA = ROOT / 'runtime/jre/bin/java.exe'
SESSION = LOCAL / 'session.json'
LOCK = LOCAL / 'run.lock'
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def message(text):
    print(text, flush=True)


def local_port(preferred):
    with socket.socket() as test:
        test.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            test.bind(('127.0.0.1', preferred))
        except OSError:
            test.bind(('127.0.0.1', 0))
        return test.getsockname()[1]


def open_browser(url, suppress):
    message('问答页面  ' + url)
    if not suppress:
        try:
            os.startfile(url)
        except OSError:
            message('请复制上方地址到浏览器。')


def read_session():
    try:
        return json.loads(SESSION.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def handle_existing(stop, no_open):
    for _ in range(20):
        session = read_session()
        if session:
            break
        time.sleep(0.25)
    if not session:
        message('正在初始化，请稍候。')
        return
    if stop:
        (LOCAL / ('stop-' + session['token'])).touch()
        message('已通知本目录的问答服务和数据库退出。')
        for _ in range(90):
            if read_session().get('token') != session['token']:
                message('已经停止。')
                return
            time.sleep(0.5)
        message('仍在停止，请查看启动窗口。')
    elif session.get('ready'):
        open_browser(session['url'], no_open)
    else:
        message('本目录的服务已经在启动，完成后会自动打开页面。')


def configure_environment(bolt):
    from dotenv import dotenv_values
    for key in ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS',
                'NODE_OPTIONS', 'NEO4J_HOME', 'NEO4J_CONF', 'NEO4J_AUTH', 'HEAP_SIZE'):
        os.environ.pop(key, None)
    os.environ['JAVA_HOME'] = str(JAVA.parent.parent)
    os.environ['NEO4J_HOME'] = 'neo4j'
    os.environ['NEO4J_CONF'] = 'neo4j/conf'
    os.environ['PATH'] = os.pathsep.join([str(ROOT / 'tools/nodejs'),str(JAVA.parent),os.environ['PATH']])
    os.environ['NEO4J_URI'] = 'bolt://127.0.0.1:' + str(bolt)
    os.environ['NEO4J_USER'] = 'neo4j'
    os.environ['EMBEDDING_BACKEND'] = 'local'
    os.environ['LLM_MODEL'] = 'deepseek-flash'
    os.environ['LLM_BASE_URL'] = 'https://api.deepseek.com/v1'
    settings = dotenv_values(ROOT / 'settings.env', encoding='utf-8-sig', interpolate=False)
    os.environ['LLM_API_KEY'] = (settings.get('LLM_API_KEY') or '').strip()
    os.environ['PYTHON_DOTENV_DISABLED'] = '1'
    os.environ['HF_HUB_OFFLINE'] = '1'


def init_database():
    # Neo4j stores its password hash separately. Generate one local credential per copy.
    key_path = LOCAL / 'database.key'
    initialized = DB / 'data/databases/system/neostore'
    if not key_path.exists():
        if initialized.exists():
            raise RuntimeError('本地数据库的连接文件缺失。请在新目录重新解压原始包。')
        with key_path.open('x',encoding='ascii') as stream:
            stream.write('A' + secrets.token_hex(20))
    secret = key_path.read_text(encoding='ascii').strip()
    if not initialized.exists():
        command = [str(JAVA),'-Xmx256m','-cp','neo4j/lib/*','-Dbasedir=neo4j',
                   'org.neo4j.server.startup.Neo4jAdminCommand','dbms','set-initial-password',secret]
        with (LOCAL/'initialize.log').open('wb') as log:
            result = subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode != 0:
            raise RuntimeError('Neo4j 初始化失败，请查看 app\\.local\\initialize.log。')
    os.environ['NEO4J_PASSWORD'] = secret


def start_database(bolt, http):
    command = [str(JAVA),'-Xms128m','-Xmx384m','-Dfile.encoding=UTF-8',
               '--add-opens=java.base/java.nio=ALL-UNNAMED',
               '--add-opens=java.base/java.io=ALL-UNNAMED',
               '--add-opens=java.base/sun.nio.ch=ALL-UNNAMED',
               '--enable-native-access=ALL-UNNAMED',
               '-cp',os.pathsep.join([str(ROOT),str(DB/'lib/*')]),
               'CourseDatabase',str(DB),str(bolt),str(http)]
    with (LOCAL/'database.log').open('wb') as log:
        return subprocess.Popen(command,cwd=ROOT,stdin=subprocess.PIPE,stdout=log,
                                stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)


def serve(args):
    os.chdir(ROOT)
    bolt = local_port(7688)
    http = local_port(7475)
    port = local_port(8501)
    token = secrets.token_hex(16)
    stop_file = LOCAL / ('stop-' + token)
    session = dict(token=token,ready=False,url=f'http://127.0.0.1:{port}/',bolt=bolt,http=http)

    def publish():
        tmp = SESSION.with_suffix('.tmp')
        tmp.write_text(json.dumps(session),encoding='utf-8')
        tmp.replace(SESSION)

    publish()
    db = None
    try:
        message('[1/3] 正在准备本地环境，首次启动需要一些时间。')
        configure_environment(bolt)
        init_database()
        if stop_file.exists():
            return
        message('[2/3] 正在启动本包的 Neo4j 数据库。')
        db = start_database(bolt,http)
        deadline = time.monotonic() + 150
        while True:
            if stop_file.exists():
                return
            if db.poll() is not None:
                raise RuntimeError('数据库未能启动，请查看 app\\.local\\database.log。')
            if time.monotonic() > deadline:
                raise RuntimeError('数据库启动超时，请查看 app\\.local\\database.log。')
            try:
                req=urllib.request.Request(f'http://127.0.0.1:{http}/',headers={'Accept':'application/json'})
                with HTTP.open(req,timeout=1) as response:
                    info=json.load(response)
                if info.get('bolt_direct','').endswith(':'+str(bolt)):
                    break
            except (OSError,ValueError):
                pass
            time.sleep(0.35)
        message('[3/3] 正在导入课程数据并加载本地向量索引。')
        import uvicorn
        import server
        app_server = uvicorn.Server(uvicorn.Config(server.app,host='127.0.0.1',port=port,
                                                   log_level='warning',access_log=False))
        done = threading.Event()

        def monitor():
            while not done.wait(0.35):
                if stop_file.exists() or db.poll() is not None:
                    app_server.should_exit=True
                    return
                if session['ready'] or not app_server.started:
                    continue
                if not server.state['ready']:
                    if server.state.get('failed'):
                        app_server.should_exit = True
                        return
                    continue
                if not server.state['graph']:
                    message('图数据库暂不可用，当前以 CSV 提供查询，请检查数据库日志。')
                message('启动完成。请保留此窗口，结束时双击“停止服务.cmd”。')
                message('课程数：%d   支撑关系：%d' % (server.state['courses'],server.state['relations']))
                session['ready']=True
                publish()
                open_browser(session['url'],args.no_browser)

        monitor_thread=threading.Thread(target=monitor,daemon=True)
        monitor_thread.start()
        try:
            app_server.run()
            if server.state.get('failed'):
                raise RuntimeError('知识库初始化失败：' + str(server.state['errors'][-1]))
            if db.poll() is not None:
                raise RuntimeError('图数据库已退出，请检查 app\\.local\\database.log。')
        finally:
            done.set()
            monitor_thread.join(timeout=3)
            server.driver.close()
    finally:
        if db is not None:
            message('正在关闭数据库，请稍候。')
            db.stdin.close()
            db.wait()
        SESSION.unlink(missing_ok=True)
        stop_file.unlink(missing_ok=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--stop',action='store_true')
    args=parser.parse_args()
    LOCAL.mkdir(exist_ok=True)
    with LOCK.open('a+b') as guard:
        guard.seek(0)
        try:
            msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            handle_existing(args.stop,args.no_browser)
            return
        if args.stop:
            message('当前目录没有正在运行的服务。')
            return
        serve(args)


if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        message('启动失败：'+str(exc))
        with (LOCAL/'error.log').open('w',encoding='utf-8') as stream:
            traceback.print_exc(file=stream)
        sys.exit(1)

