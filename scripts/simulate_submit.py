import urllib.parse
import urllib.request
import http.cookiejar

BASE='http://localhost:8000'

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

login_data = urllib.parse.urlencode({'login':'RAFAEL','senha':'@21314100'}).encode()
req = urllib.request.Request(BASE+'/login', data=login_data)
resp = opener.open(req)
print('Login status:', resp.getcode())

post_fields = {
    'conteudo_id': '27',
    'pergunta_id': '5',
    'resposta': 'A APR serve para identificar os riscos e definir medidas de controle. O técnico deve suspender o trabalho até sinalizar a via, estabilizar a escada e garantir o afastamento da rede elétrica.',
    'opcao_id': '16',
    'indice': '0'
}

data = urllib.parse.urlencode(post_fields).encode()
req2 = urllib.request.Request(BASE+'/conteudos/proximo', data=data)
resp2 = opener.open(req2)
print('Submit status:', resp2.getcode())
text = resp2.read(500).decode('utf-8', errors='ignore')
print('Response snippet:', text[:200])
