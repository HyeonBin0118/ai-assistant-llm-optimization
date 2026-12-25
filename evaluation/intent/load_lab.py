"""V11/12. Localhost only, simulated provider. Run as a module."""
import http.client
import json
import statistics
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import ceil
from evaluation.intent.policy_lab import interaction


def local(text):
    outcome=interaction(text,'narrow')
    return 'preview' if outcome=='direct' else outcome


WORK = [('금요일 오전 9시 회의 있어','preview'),('금요일 오전 9시 회의 있어?','query'),
        ('그거 저장해줘','clarify'),('내일 면접 등록해줘','preview'),('담주 일정 알려 주라','query')]


class Breaker:
    def __init__(self):
        self.failures=0
        self.until=0
        self.probing=False
        self.lock=threading.Lock()
        self.generation=0
        self.calls=0

    def invoke(self, service, clock=time.monotonic):
        with self.lock:
            if clock()<self.until or self.probing:
                return 'unavailable'
            self.probing=bool(self.until)
            epoch=self.generation
            self.calls+=1
        try:
            value=service()
            if value not in ('preview','query','clarify'):
                raise ValueError('bad label')
        except (ValueError, OSError):
            value='unavailable'
        with self.lock:
            if epoch==self.generation:
                self.failures=self.failures+1 if value=='unavailable' else 0
                if self.failures>=3:
                    self.until=clock()+.25
                    self.generation+=1
                else:
                    self.until=0
                self.probing=False
        return value


class Server(ThreadingHTTPServer):
    request_queue_size=64


class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):
        pass

    def do_POST(self):
        n=int(self.headers.get('Content-Length','0'))
        if self.path!='/classify' or not 0<n<=1024:
            self.send_error(400)
            return
        t=self.rfile.read(n).decode()
        value=local(t)
        if value=='defer':
            def fake():
                if self.server.mode in ('outage','breaker','guarded'):
                    time.sleep(.04)
                    raise TimeoutError()
                if self.server.mode in ('delay','healthy_guarded'):
                    time.sleep(.04)
                return 'query'
            if self.server.mode in ('guarded','healthy_guarded'):
                # Bound in-flight calls. Wait at most 500 ms for one of four slots.
                if self.server.slots.acquire(timeout=.5):
                    try:
                        value=self.server.guard.invoke(fake)
                    finally:
                        self.server.slots.release()
                else:
                    value='unavailable'
            elif self.server.mode=='breaker':
                value=self.server.guard.invoke(fake)
            else:
                try:
                    value=fake()
                except TimeoutError:
                    value='unavailable'
        raw=value.encode()
        self.send_response(503 if value=='unavailable' else 200)
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def benchmark(mode,clients,n=160):
    assert [local(t) for t,_ in WORK]==['preview','query','clarify','preview','defer']
    with Server(('127.0.0.1',0),Handler) as srv:
        srv.mode=mode
        srv.slots=threading.BoundedSemaphore(4)
        srv.guard=Breaker()
        server=threading.Thread(target=srv.serve_forever,args=(.02,),daemon=True)
        server.start()
        start=[]
        barrier=threading.Barrier(clients,action=lambda:start.append(time.perf_counter()),timeout=10)
        def worker(i):
            with_client=http.client.HTTPConnection(*srv.server_address,timeout=5)
            log=[]
            try:
                def request(t):
                    with_client.request('POST','/classify',t.encode())
                    reply=with_client.getresponse()
                    return reply.status,reply.read().decode()
                request(WORK[0][0])
                barrier.wait()
                for j in range(i,n,clients):
                    t,want=WORK[j%5]
                    before=time.perf_counter()
                    status,out=request(t)
                    log.append(((time.perf_counter()-before)*1000,status,out==want,j%5))
                return log,time.perf_counter()
            finally:
                with_client.close()
        try:
            with ThreadPoolExecutor(max_workers=clients) as pool:
                results=list(pool.map(worker,range(clients)))
        finally:
            srv.shutdown()
            server.join()
        rows=[x for batch,_ in results for x in batch]
        seconds=max(t for _,t in results)-start[0]
        assert len(rows)==n
        times=sorted(x[0] for x in rows)
        return dict(rps=round(n/seconds,1),avg=round(statistics.mean(times),2),
                    p95=round(times[ceil(.95*n)-1],2),success=sum(x[2] for x in rows),
                    errors=sum(x[1]!=200 for x in rows),
                    local_ok=sum(x[2] for x in rows if x[3]!=4),
                    calls=srv.guard.calls if mode in ('breaker','guarded','healthy_guarded') else n//5)


def run():
    for clients in (1,8,32):
        for mode in ('instant','delay','outage','breaker','guarded','healthy_guarded'):
            rows=[benchmark(mode,clients) for _ in range(3)]
            print(clients,mode,json.dumps({k:statistics.median(x[k] for x in rows) for k in rows[0]}),
                  'calls',[x['calls'] for x in rows],flush=True)


if __name__=='__main__':
    run()
