"""
BONECO DOS PODERES
------------------
- Faça PINÇA (polegar + indicador) perto do boneco para PEGAR, PUXAR e JOGAR ele.
- Com a mão aberta você EMPURRA o boneco com as pontas dos dedos.
- Piscar o olho DIREITO  -> cai um RAIO no boneco
- Piscar o olho ESQUERDO -> cai um METEORO no boneco
- ABRIR A BOCA           -> EXPLOSÃO DE LUZ BRANCA
- SEU CORPO (braços, pernas, tronco, cabeça) empurra o boneco. Mexa rápido para dar SOCO/CHUTE!
- DOIS BRAÇOS levantados -> ANTIGRAVIDADE (o boneco flutua)
- Cada braço levantado acende um LED no Arduino (se USAR_ARDUINO = True)
- VOZ: "mísseis" -> chuva de mísseis teleguiados | "homem de ferro" -> braços de armadura e
  LASER saindo do dedo indicador quando ele fica reto | "desligar" -> tira a armadura
  (também funciona falar "raio", "meteoro" e "luz")
Teclas: 1 raio | 2 meteoro | 3 luz | 4 mísseis | 5 homem de ferro | R reseta o boneco | ESC sair
"""
import os
import json
import math
import time
import queue
import random
import zipfile
import threading
import unicodedata
import urllib.request

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

# ============================================================
#              CONFIGURAÇÕES - MEXA AQUI À VONTADE
# ============================================================
# Cores na ordem (AZUL, VERDE, VERMELHO)

# --- CÂMERA ---
LARGURA_CAMERA = 1280
ALTURA_CAMERA = 720

# --- BONECO ---
ESCALA_BONECO = 1.3            # Tamanho do boneco
COR_BONECO = (255, 255, 255)   # Cor do corpo
COR_CABECA = (80, 200, 255)    # Cor da cabeça
COR_CHOQUE = (0, 255, 255)     # Cor quando leva choque do raio
ESPESSURA_BONECO = 10          # Grossura do corpo
GRAVIDADE = 0.9                # Força da gravidade
AMORTECIMENTO = 0.985          # 1.0 = nunca para | menor = para mais rápido
ATRITO_CHAO = 0.75             # Quanto ele "escorrega" no chão (menor = gruda mais)

# --- MÃOS ---
LIMITE_PINCA = 0.35            # Quão perto o polegar e o indicador precisam ficar para pegar
RAIO_PEGAR = 80                # Distância máxima (pixels) para conseguir pegar uma parte do boneco
RAIO_DEDO = 28                 # Tamanho da "área de empurrão" de cada ponta de dedo
MOSTRAR_MAOS = True            # Desenha as mãos na tela
COR_MAO = (200, 200, 200)
COR_PINCA = (0, 255, 0)

# --- ROSTO ---
LIMITE_OLHO_FECHADO = 0.20     # EAR abaixo disso = olho fechado
DIFERENCA_PISCADA = 0.05       # Quanto o outro olho precisa estar MAIS aberto (para não confundir com piscar os dois)
TEMPO_PISCADA = 0.12           # Tempo (s) com um olho fechado para disparar
LIMITE_BOCA = 0.45             # Abertura da boca acima disso = boca aberta
ESPERA_ENTRE_PODERES = 0.8     # Tempo mínimo (s) entre um poder e outro igual
MOSTRAR_VALORES = True         # Mostra os valores dos olhos e da boca (para ajustar os limites)

# --- CORPO (seu corpo inteiro empurra e bate no boneco) ---
USAR_CORPO = True              # False = desliga o corpo (se o jogo ficar lento)
MODELO_CORPO = "lite"          # "lite" = mais rápido | "full" = mais preciso
FORCA_CORPO = 0.9              # Força das pancadas do corpo (soco, chute)
VELOCIDADE_SOCO = 18           # Velocidade mínima para contar como SOCO (solta faíscas)
GROSSURA_CORPO = 0.12          # Grossura dos braços/pernas (em relação à largura dos ombros)
SUAVIZAR_CORPO = 0.4           # 0 = sem suavizar | perto de 1 = bem suave (mais atrasado)
VISIBILIDADE_MINIMA = 0.5      # Partes do corpo menos visíveis que isso são ignoradas
PARTE_DO_BRACO = "punho"       # "punho" = mão acima do ombro | "cotovelo" = cotovelo acima do ombro
MARGEM_BRACO = 0.03            # Folga para o braço não ficar ligando/desligando na altura do ombro
FORCA_FLUTUAR = 0.35           # Força da antigravidade com os DOIS braços levantados
MOSTRAR_CORPO = True           # Desenha o seu esqueleto e a área que bate no boneco
COR_CORPO = (255, 200, 120)    # Cor do seu esqueleto
COR_BRACO_LEVANTADO = (0, 255, 0)

# --- COMANDOS DE VOZ ---
USAR_VOZ = True                # Precisa de: pip install vosk sounddevice
# Frase que você fala -> o que acontece
COMANDOS_VOZ = {
    "mísseis": "misseis",
    "míssil": "misseis",
    "homem de ferro": "ironman",
    "desligar": "desligar",
    "raio": "raio",
    "meteoro": "meteoro",
    "luz": "luz",
}
MODELO_VOZ = "vosk-model-small-pt-0.3"   # Modelo de português (uns 30 MB, baixa sozinho)

# --- MÍSSEIS ---
QUANTIDADE_MISSEIS = 6
VELOCIDADE_MISSIL = 13
CURVA_MISSIL = 0.07            # Quanto o míssil consegue virar para seguir o boneco (teleguiado)

# --- HOMEM DE FERRO ---
COR_ARMADURA = (0, 0, 200)     # Vermelho
COR_DOURADO = (0, 190, 255)    # Dourado
FORCA_LASER = 4.0              # Força com que o laser empurra o boneco
DEDO_RETO = 0.92               # Quão reto o indicador precisa estar (1.0 = perfeitamente reto)
EXIGIR_ARMINHA = False         # True = só atira com os outros dedos dobrados (mão de "arminha")

# --- ARDUINO (opcional) ---
USAR_ARDUINO = False           # True = pisca os LEDs e apita o buzzer nos poderes
PORTA = "COM3"                 # Porta do Arduino
LED_1 = 12                     # LED do seu braço ESQUERDO (e dos poderes)
LED_2 = 13                     # LED do seu braço DIREITO (e dos poderes)
BUZZER = 5
VOLUME_BUZZER = 0.5
# ============================================================

ESQUELETO_MAO = [
    (0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
]

# Olhos (já corrigidos para a imagem espelhada: "direito" = o SEU olho direito)
OLHO_DIREITO = [362, 385, 387, 263, 373, 380]
OLHO_ESQUERDO = [33, 160, 158, 133, 153, 144]
BOCA_CIMA, BOCA_BAIXO, BOCA_CANTO_E, BOCA_CANTO_D = 13, 14, 61, 291

# Partes do corpo que batem no boneco (pontos do MediaPipe Pose)
COLISAO_CORPO = [
    (11, 13), (13, 15), (12, 14), (14, 16),     # Braços
    (15, 19), (16, 20),                         # Mãos
    (11, 12), (11, 23), (12, 24), (23, 24),     # Tronco
    (23, 25), (25, 27), (24, 26), (26, 28),     # Pernas
    (27, 31), (28, 32),                         # Pés
]
# Imagem espelhada: o lado 11/13/15 do MediaPipe é o SEU braço direito
BRACOS = {
    "direito":  {"ombro": 11, "cotovelo": 13, "punho": 15, "led": "led2"},
    "esquerdo": {"ombro": 12, "cotovelo": 14, "punho": 16, "led": "led1"},
}


def agora():
    return time.monotonic()


def baixar_modelo(nome, url):
    if not os.path.exists(nome):
        print(f"Baixando {nome} (só acontece uma vez)...")
        urllib.request.urlretrieve(url, nome)
        print("Pronto!")


# ============================================================
#                         O BONECO
# ============================================================
class Boneco:
    # Pontos: 0 cabeça, 1 pescoço, 2 quadril, 3 cotovelo E, 4 mão E, 5 cotovelo D, 6 mão D,
    #         7 joelho E, 8 pé E, 9 joelho D, 10 pé D
    FORMATO = [(0, -110), (0, -78), (0, 0), (-35, -55), (-62, -28), (35, -55), (62, -28),
               (-16, 48), (-22, 100), (16, 48), (22, 100)]
    OSSOS = [(0, 1), (1, 2), (1, 3), (3, 4), (1, 5), (5, 6), (2, 7), (7, 8), (2, 9), (9, 10)]
    EXTRAS = [(0, 2), (8, 10)]   # Ligações invisíveis que deixam o corpo mais firme

    def __init__(self, x, y):
        self.criar(x, y)

    def criar(self, x, y):
        s = ESCALA_BONECO
        self.pos = np.array([[x + px * s, y + py * s] for px, py in self.FORMATO], dtype=float)
        self.ant = self.pos.copy()      # Posição anterior (a física usa isso para saber a velocidade)
        self.ligacoes = self.OSSOS + self.EXTRAS
        self.tamanhos = [float(np.linalg.norm(self.pos[a] - self.pos[b])) for a, b in self.ligacoes]
        # O pé-pé pode ficar mais solto (só impede as pernas de cruzarem demais)
        self.raio_cabeca = 22 * s
        self.choque_ate = 0
        self.tonto_ate = 0

    def mais_proximo(self, x, y):
        d = np.hypot(self.pos[:, 0] - x, self.pos[:, 1] - y)
        d[0] -= self.raio_cabeca          # A cabeça é grande, fica mais fácil de pegar
        i = int(np.argmin(d))
        return i, d[i]

    def impulso(self, cx, cy, forca, raio, para_cima=0.0):
        """Empurra o boneco para longe do ponto (cx, cy)."""
        for i in range(len(self.pos)):
            dx, dy = self.pos[i, 0] - cx, self.pos[i, 1] - cy
            d = math.hypot(dx, dy) or 1
            if d < raio:
                f = forca * (1 - d / raio)
                self.ant[i, 0] -= dx / d * f
                self.ant[i, 1] -= dy / d * f - para_cima

    def colidir_segmento(self, a, b, va, vb, raio):
        """
        Uma parte do seu corpo (um 'tubo' de a até b) empurra o boneco.
        va e vb são as velocidades das pontas: se você mexer rápido, vira pancada.
        Retorna (x, y, velocidade) do ponto de batida, ou None se não encostou.
        """
        a = np.asarray(a, dtype=float)
        b = np.asarray(b, dtype=float)
        ab = b - a
        l2 = float(ab @ ab)
        ap = self.pos - a
        t = np.clip(ap @ ab / l2, 0, 1) if l2 > 1e-6 else np.zeros(len(self.pos))
        perto = a + t[:, None] * ab                     # Ponto do tubo mais perto de cada parte do boneco
        d = self.pos - perto
        dist = np.hypot(d[:, 0], d[:, 1])
        raios = np.full(len(self.pos), ESPESSURA_BONECO / 2)
        raios[0] = self.raio_cabeca
        r = raio + raios
        m = dist < r
        if not m.any():
            return None

        dist_m = np.maximum(dist[m], 1e-3)
        normal = d[m] / dist_m[:, None]
        normal[dist[m] < 1e-3] = (0, -1)                # Bem em cima: empurra para cima
        nova = perto[m] + normal * r[m][:, None]
        empurrao = nova - self.pos[m]
        self.pos[m] = nova
        self.ant[m] += empurrao * 0.6                   # Absorve parte do empurrão (não fica quicando)

        vel = np.asarray(va, dtype=float) * (1 - t[m])[:, None] + np.asarray(vb, dtype=float) * t[m][:, None]
        self.ant[m] -= vel * FORCA_CORPO                # Passa a velocidade do seu corpo para o boneco
        rapidez = np.hypot(vel[:, 0], vel[:, 1])
        i = int(np.argmax(rapidez))
        return perto[m][i][0], perto[m][i][1], float(rapidez[i])

    def acertar_laser(self, x0, y0, dx, dy, grossura):
        """Vê se o laser (sai de x0,y0 na direção dx,dy) acerta o boneco. Retorna (parte, distância) ou None."""
        vx = self.pos[:, 0] - x0
        vy = self.pos[:, 1] - y0
        t = vx * dx + vy * dy                      # Distância ao longo do laser
        perp = np.abs(vx * dy - vy * dx)           # Distância de lado até o laser
        raios = np.full(len(self.pos), ESPESSURA_BONECO / 2 + grossura)
        raios[0] = self.raio_cabeca + grossura
        m = (t > 0) & (perp < raios)
        if not m.any():
            return None
        entrada = t - np.sqrt(np.maximum(raios ** 2 - perp ** 2, 0))
        entrada[~m] = np.inf
        i = int(np.argmin(entrada))
        return i, max(0.0, float(entrada[i]))

    def atualizar(self, largura, altura, presos, dedos, segmentos=(), flutuar=False):
        t = agora()
        # 1) Movimento (física Verlet)
        vel = (self.pos - self.ant) * AMORTECIMENTO
        rapidez = np.hypot(vel[:, 0], vel[:, 1])
        limite = 70
        excesso = rapidez > limite
        vel[excesso] *= (limite / rapidez[excesso])[:, None]
        self.ant = self.pos.copy()
        self.pos += vel
        self.pos[:, 1] += -GRAVIDADE * FORCA_FLUTUAR if flutuar else GRAVIDADE   # Antigravidade!

        # 1b) Seu corpo bate no boneco
        impactos = []
        for a, b, va, vb, raio in segmentos:
            batida = self.colidir_segmento(a, b, va, vb, raio)
            if batida:
                impactos.append(batida)

        # 2) Tremedeira do choque
        if t < self.choque_ate:
            self.pos += np.random.uniform(-5, 5, self.pos.shape)

        # 3) Pontas dos dedos empurram o boneco
        for fx, fy in dedos:
            dx = self.pos[:, 0] - fx
            dy = self.pos[:, 1] - fy
            d = np.hypot(dx, dy)
            raio = np.full(len(d), RAIO_DEDO, dtype=float)
            raio[0] += self.raio_cabeca
            m = (d < raio) & (d > 0.01)
            if m.any():
                empurra = (raio[m] - d[m]) / d[m]
                self.pos[m, 0] += dx[m] * empurra
                self.pos[m, 1] += dy[m] * empurra

        # 4) Mantém os ossos no tamanho certo (várias vezes para ficar firme)
        chao = altura - 10
        for _ in range(8):
            for (a, b), tamanho in zip(self.ligacoes, self.tamanhos):
                dx = self.pos[b, 0] - self.pos[a, 0]
                dy = self.pos[b, 1] - self.pos[a, 1]
                d = math.hypot(dx, dy) or 0.001
                if (a, b) == (8, 10) and d > tamanho:
                    continue                      # Pés podem se afastar, só não podem cruzar demais
                dif = (d - tamanho) / d
                a_preso, b_preso = a in presos, b in presos
                if a_preso and b_preso:
                    continue
                if a_preso:
                    self.pos[b, 0] -= dx * dif
                    self.pos[b, 1] -= dy * dif
                elif b_preso:
                    self.pos[a, 0] += dx * dif
                    self.pos[a, 1] += dy * dif
                else:
                    self.pos[a, 0] += dx * dif * 0.5
                    self.pos[a, 1] += dy * dif * 0.5
                    self.pos[b, 0] -= dx * dif * 0.5
                    self.pos[b, 1] -= dy * dif * 0.5

            # Partes presas seguem a mão
            for i, (x, y) in presos.items():
                self.pos[i] = (x, y)

            # Paredes e chão
            for i in range(len(self.pos)):
                r = self.raio_cabeca if i == 0 else ESPESSURA_BONECO / 2
                self.pos[i, 0] = min(max(self.pos[i, 0], r), largura - r)
                self.pos[i, 1] = min(max(self.pos[i, 1], r), chao - r)

        # 5) Atrito no chão
        for i in range(len(self.pos)):
            r = self.raio_cabeca if i == 0 else ESPESSURA_BONECO / 2
            if self.pos[i, 1] >= chao - r - 0.5:
                self.ant[i, 0] = self.pos[i, 0] - (self.pos[i, 0] - self.ant[i, 0]) * ATRITO_CHAO

        return impactos

    def desenhar(self, img):
        t = agora()
        choque = t < self.choque_ate
        cor = COR_CHOQUE if (choque and int(t * 25) % 2) else COR_BONECO
        p = [(int(x), int(y)) for x, y in self.pos]

        for a, b in self.OSSOS:
            cv2.line(img, p[a], p[b], cor, ESPESSURA_BONECO, cv2.LINE_AA)
        for i in range(1, len(p)):
            cv2.circle(img, p[i], ESPESSURA_BONECO // 2 + 2, cor, -1, cv2.LINE_AA)

        # Cabeça
        r = int(self.raio_cabeca)
        cor_cabeca = COR_CHOQUE if choque else COR_CABECA
        cv2.circle(img, p[0], r, cor_cabeca, -1, cv2.LINE_AA)
        cv2.circle(img, p[0], r, (40, 40, 40), 2, cv2.LINE_AA)

        # Rosto do boneco (gira junto com a cabeça)
        cima = self.pos[0] - self.pos[1]
        cima /= (np.linalg.norm(cima) or 1)
        lado = np.array([-cima[1], cima[0]])
        centro = self.pos[0]
        tam = r * 0.22
        for sinal in (-1, 1):
            olho = centro + cima * r * 0.2 + lado * r * 0.38 * sinal
            ox, oy = int(olho[0]), int(olho[1])
            if t < self.tonto_ate:   # Olhos de X quando está tonto
                k = int(tam)
                cv2.line(img, (ox - k, oy - k), (ox + k, oy + k), (30, 30, 30), 2, cv2.LINE_AA)
                cv2.line(img, (ox - k, oy + k), (ox + k, oy - k), (30, 30, 30), 2, cv2.LINE_AA)
            else:
                cv2.circle(img, (ox, oy), max(2, int(tam * 0.7)), (30, 30, 30), -1, cv2.LINE_AA)
        boca = centro - cima * r * 0.4
        b1 = boca + lado * r * 0.3
        b2 = boca - lado * r * 0.3
        if t < self.tonto_ate:
            cv2.circle(img, (int(boca[0]), int(boca[1])), max(3, int(r * 0.18)), (30, 30, 30), 2, cv2.LINE_AA)
        else:
            cv2.line(img, (int(b1[0]), int(b1[1])), (int(b2[0]), int(b2[1])), (30, 30, 30), 2, cv2.LINE_AA)


# ============================================================
#                        OS EFEITOS
# ============================================================
class Particula:
    def __init__(self, x, y, vx, vy, vida, cor, tam, grav):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.vida = self.vida_max = vida
        self.cor, self.tam, self.grav = cor, tam, grav

    def atualizar(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += self.grav
        self.vx *= 0.97
        self.vida -= 1
        return self.vida > 0

    def desenhar(self, camada):
        k = self.vida / self.vida_max
        cor = tuple(int(c * k) for c in self.cor)
        cv2.circle(camada, (int(self.x), int(self.y)), max(1, int(self.tam * k)), cor, -1, cv2.LINE_AA)


def zigue_zague(x0, y0, x1, y1, desvio, nivel):
    """Gera o caminho torto do raio (vai quebrando a linha no meio várias vezes)."""
    if nivel == 0:
        return [(x0, y0), (x1, y1)]
    mx = (x0 + x1) / 2 + random.uniform(-desvio, desvio)
    my = (y0 + y1) / 2 + random.uniform(-desvio, desvio) * 0.3
    return zigue_zague(x0, y0, mx, my, desvio / 2, nivel - 1)[:-1] + zigue_zague(mx, my, x1, y1, desvio / 2, nivel - 1)


class Raio:
    DURACAO = 0.55

    def __init__(self, alvo_x, alvo_y):
        self.inicio = agora()
        x0 = alvo_x + random.uniform(-120, 120)
        self.caminhos = [zigue_zague(x0, 0, alvo_x, alvo_y, 140, 6)]
        principal = self.caminhos[0]
        for _ in range(3):   # Galhos do raio
            px, py = principal[random.randint(len(principal) // 4, len(principal) * 3 // 4)]
            self.caminhos.append(zigue_zague(px, py, px + random.uniform(-180, 180),
                                             py + random.uniform(60, 180), 60, 4))

    def vivo(self):
        return agora() - self.inicio < self.DURACAO

    def desenhar(self, camada):
        t = (agora() - self.inicio) / self.DURACAO
        if int(t * 18) % 3 == 2:   # Pisca (efeito de raio de verdade)
            return
        brilho = 1 - t
        for n, caminho in enumerate(self.caminhos):
            pts = np.array(caminho, dtype=np.int32).reshape(-1, 1, 2)
            grossura = 14 if n == 0 else 6
            cv2.polylines(camada, [pts], False, (int(255 * brilho), int(160 * brilho), int(90 * brilho)),
                          grossura, cv2.LINE_AA)
            cv2.polylines(camada, [pts], False, (int(255 * brilho),) * 3, max(1, grossura // 4), cv2.LINE_AA)


class Meteoro:
    VELOCIDADE = 22

    def __init__(self, alvo_x, alvo_y, largura):
        lado = random.choice([-1, 1])
        self.x = min(max(alvo_x + lado * random.uniform(350, 550), -100), largura + 100)
        self.y = -80.0
        self.alvo_y = alvo_y
        d = math.hypot(alvo_x - self.x, alvo_y - self.y) or 1
        self.vx = (alvo_x - self.x) / d * self.VELOCIDADE
        self.vy = (alvo_y - self.y) / d * self.VELOCIDADE
        self.rastro = []

    def atualizar(self, altura):
        """Retorna True quando bate (hora de explodir)."""
        self.rastro.append((self.x, self.y))
        if len(self.rastro) > 18:
            self.rastro.pop(0)
        self.x += self.vx
        self.y += self.vy
        return self.y >= self.alvo_y or self.y >= altura - 15

    def desenhar_fogo(self, camada):
        n = len(self.rastro)
        for i, (x, y) in enumerate(self.rastro):   # Rastro de fogo
            k = (i + 1) / n
            cv2.circle(camada, (int(x), int(y)), int(6 + 22 * k), (0, int(60 + 100 * k), int(220 * k)), -1, cv2.LINE_AA)
        cv2.circle(camada, (int(self.x), int(self.y)), 38, (0, 90, 200), -1, cv2.LINE_AA)    # Brilho

    def desenhar_pedra(self, img):
        x, y = int(self.x), int(self.y)
        cv2.circle(img, (x, y), 20, (30, 45, 70), -1, cv2.LINE_AA)            # Pedra
        cv2.circle(img, (x - 6, y - 6), 7, (60, 90, 130), -1, cv2.LINE_AA)    # Parte iluminada
        cv2.circle(img, (x + 6, y + 5), 4, (20, 30, 45), -1, cv2.LINE_AA)     # Buraquinho
        cv2.circle(img, (x, y), 20, (0, 140, 255), 2, cv2.LINE_AA)            # Borda pegando fogo


class Missil:
    """Míssil teleguiado: cai do céu e vai virando para seguir uma parte do boneco."""

    def __init__(self, x, atraso, parte):
        self.x, self.y = x, -60.0
        self.ang = math.pi / 2 + random.uniform(-0.4, 0.4)   # Começa apontando para baixo
        self.inicio = agora() + atraso
        self.parte = parte

    def ativo(self):
        return agora() >= self.inicio

    def atualizar(self, boneco, altura):
        """Retorna True quando bate (hora de explodir)."""
        if not self.ativo():
            return False
        ax, ay = boneco.pos[self.parte]
        desejado = math.atan2(ay - self.y, ax - self.x)
        dif = (desejado - self.ang + math.pi) % (2 * math.pi) - math.pi
        self.ang += max(-CURVA_MISSIL, min(CURVA_MISSIL, dif))
        self.x += math.cos(self.ang) * VELOCIDADE_MISSIL
        self.y += math.sin(self.ang) * VELOCIDADE_MISSIL
        return math.hypot(ax - self.x, ay - self.y) < 30 or self.y >= altura - 15

    def traseira(self):
        return self.x - math.cos(self.ang) * 26, self.y - math.sin(self.ang) * 26

    def _forma(self, pontos):
        c, s = math.cos(self.ang), math.sin(self.ang)
        return np.array([[self.x + px * c - py * s, self.y + px * s + py * c] for px, py in pontos], dtype=np.int32)

    def desenhar_fogo(self, camada):
        if not self.ativo():
            return
        tx, ty = self.traseira()
        r = random.randint(8, 13)
        cv2.circle(camada, (int(tx), int(ty)), r + 6, (0, 70, 200), -1, cv2.LINE_AA)
        cv2.circle(camada, (int(tx), int(ty)), r - 3, (80, 220, 255), -1, cv2.LINE_AA)

    def desenhar_corpo(self, img):
        if not self.ativo():
            return
        cv2.fillPoly(img, [self._forma([(-22, -6), (16, -6), (16, 6), (-22, 6)])], (210, 210, 210), cv2.LINE_AA)
        cv2.fillPoly(img, [self._forma([(16, -6), (30, 0), (16, 6)])], (0, 0, 220), cv2.LINE_AA)           # Ponta
        cv2.fillPoly(img, [self._forma([(-22, -6), (-30, -15), (-12, -6)])], (0, 0, 220), cv2.LINE_AA)    # Aletas
        cv2.fillPoly(img, [self._forma([(-22, 6), (-30, 15), (-12, 6)])], (0, 0, 220), cv2.LINE_AA)
        cv2.polylines(img, [self._forma([(-22, -6), (16, -6), (16, 6), (-22, 6)])], True, (60, 60, 60), 1, cv2.LINE_AA)


class Onda:
    """Anel que cresce e some (onda de choque)."""

    def __init__(self, x, y, raio_max, cor, duracao, grossura):
        self.x, self.y, self.raio_max, self.cor = x, y, raio_max, cor
        self.duracao, self.grossura = duracao, grossura
        self.inicio = agora()

    def vivo(self):
        return agora() - self.inicio < self.duracao

    def desenhar(self, camada):
        t = (agora() - self.inicio) / self.duracao
        cor = tuple(int(c * (1 - t)) for c in self.cor)
        cv2.circle(camada, (int(self.x), int(self.y)), int(self.raio_max * t) + 1, cor,
                   max(1, int(self.grossura * (1 - t))), cv2.LINE_AA)


class Flash:
    """Tela inteira brilhando de uma cor e voltando ao normal."""

    def __init__(self, cor, forca, duracao):
        self.cor, self.forca, self.duracao = cor, forca, duracao
        self.inicio = agora()

    def vivo(self):
        return agora() - self.inicio < self.duracao

    def aplicar(self, img):
        t = (agora() - self.inicio) / self.duracao
        a = self.forca * (1 - t) ** 2
        if a <= 0.01:
            return img
        cor_img = np.empty_like(img)
        cor_img[:] = self.cor
        return cv2.addWeighted(img, 1 - a, cor_img, a, 0)


# ============================================================
#                     ARDUINO (OPCIONAL)
# ============================================================
class ArduinoEfeitos:
    def __init__(self):
        self.ok = False
        if not USAR_ARDUINO:
            return
        try:
            from pyfirmata2 import Arduino
            self.board = Arduino(PORTA)
            self.pinos = {
                "led1": self.board.get_pin(f"d:{LED_1}:o"),
                "led2": self.board.get_pin(f"d:{LED_2}:o"),
                "buzzer": self.board.get_pin(f"d:{BUZZER}:p"),
            }
            self.desligar_em = {}   # Ligado por um tempo (poderes)
            self.fixo = {}          # Ligado enquanto a condição valer (braço levantado)
            self.estado = {}        # O que já foi mandado para a placa
            self.ok = True
            print("Arduino conectado!")
        except Exception as erro:
            print("Não consegui conectar no Arduino, seguindo sem ele:", erro)

    def acionar(self, nomes, duracao):
        """Liga por um tempo (usado nos poderes)."""
        if not self.ok:
            return
        for nome in nomes:
            self.desligar_em[nome] = max(self.desligar_em.get(nome, 0), agora() + duracao)

    def definir_fixo(self, nome, ligado):
        """Liga/desliga enquanto algo estiver acontecendo (usado nos braços)."""
        if self.ok:
            self.fixo[nome] = ligado

    def atualizar(self):
        if not self.ok:
            return
        t = agora()
        for nome, pino in self.pinos.items():
            ligado = self.fixo.get(nome, False) or self.desligar_em.get(nome, 0) > t
            if self.estado.get(nome) != ligado:       # Só manda quando muda
                pino.write((VOLUME_BUZZER if nome == "buzzer" else 1) if ligado else 0)
                self.estado[nome] = ligado

    def fechar(self):
        if self.ok:
            for p in self.pinos.values():
                p.write(0)
            self.board.exit()


# ============================================================
#                     COMANDOS DE VOZ
# ============================================================
def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


class OuvinteVoz:
    """Fica ouvindo o microfone em paralelo (não trava a câmera) e manda os comandos para o jogo."""

    def __init__(self):
        self.comandos = queue.Queue()
        self.status = "Voz desligada"
        self.ouvido = ""            # Última frase reconhecida (aparece na tela)
        self.ouvido_quando = 0
        if not USAR_VOZ:
            return
        try:
            import vosk  # noqa: F401
            import sounddevice  # noqa: F401
        except ImportError:
            self.status = "Voz desligada: pip install vosk sounddevice"
            print(self.status)
            return
        self.status = "Voz: carregando..."
        threading.Thread(target=self._rodar, daemon=True).start()

    def _baixar_modelo(self):
        if os.path.isdir(MODELO_VOZ):
            return
        self.status = "Voz: baixando modelo (so na 1a vez)..."
        print("Baixando o modelo de voz em português (uns 30 MB, só na primeira vez)...")
        arquivo = MODELO_VOZ + ".zip"
        urllib.request.urlretrieve(f"https://alphacephei.com/vosk/models/{arquivo}", arquivo)
        with zipfile.ZipFile(arquivo) as z:
            z.extractall(".")
        os.remove(arquivo)
        print("Modelo de voz pronto!")

    def _procurar(self, texto, ja_disparou):
        """Procura comandos no que foi falado. Cada comando só dispara uma vez por frase."""
        limpo = sem_acento(texto)
        achou = False
        for frase, comando in COMANDOS_VOZ.items():
            if sem_acento(frase) in limpo and comando not in ja_disparou:
                ja_disparou.add(comando)
                self.comandos.put(comando)
                achou = True
        if achou:
            self.ouvido, self.ouvido_quando = texto, agora()

    def _rodar(self):
        try:
            import vosk
            import sounddevice as sd
            vosk.SetLogLevel(-1)
            self._baixar_modelo()
            modelo = vosk.Model(MODELO_VOZ)
            taxa = int(sd.query_devices(kind="input")["default_samplerate"])
            # Só deixa reconhecer as palavras de comando ([unk] = qualquer outra coisa). Fica bem mais certeiro.
            gramatica = json.dumps(list(COMANDOS_VOZ.keys()) + ["[unk]"], ensure_ascii=False)
            rec = vosk.KaldiRecognizer(modelo, taxa, gramatica)
            audio = queue.Queue()

            def receber(dados, quadros, tempo, status):
                audio.put(bytes(dados))

            with sd.RawInputStream(samplerate=taxa, blocksize=taxa // 4, dtype="int16", channels=1, callback=receber):
                self.status = "Voz: ouvindo"
                print("Voz ligada! Fale os comandos.")
                ja_disparou = set()
                while True:
                    dados = audio.get()
                    if rec.AcceptWaveform(dados):                      # Terminou uma frase
                        self._procurar(json.loads(rec.Result()).get("text", ""), ja_disparou)
                        ja_disparou = set()
                    else:                                              # Ainda falando (resposta mais rápida)
                        self._procurar(json.loads(rec.PartialResult()).get("partial", ""), ja_disparou)
        except Exception as erro:
            self.status = "Voz com erro (veja o terminal)"
            print("Erro na voz:", erro)

    def pegar_comandos(self):
        lista = []
        while not self.comandos.empty():
            lista.append(self.comandos.get_nowait())
        return lista


# ============================================================
#                      FUNÇÕES DO ROSTO
# ============================================================
def ear(face, indices):
    p = [face[i] for i in indices]
    v1 = math.dist((p[1].x, p[1].y), (p[5].x, p[5].y))
    v2 = math.dist((p[2].x, p[2].y), (p[4].x, p[4].y))
    h = math.dist((p[0].x, p[0].y), (p[3].x, p[3].y)) or 1e-6
    return (v1 + v2) / (2 * h)


def abertura_boca(face):
    vertical = math.dist((face[BOCA_CIMA].x, face[BOCA_CIMA].y), (face[BOCA_BAIXO].x, face[BOCA_BAIXO].y))
    horizontal = math.dist((face[BOCA_CANTO_E].x, face[BOCA_CANTO_E].y),
                           (face[BOCA_CANTO_D].x, face[BOCA_CANTO_D].y)) or 1e-6
    return vertical / horizontal


def texto(img, msg, x, y, tam=0.6, cor=(255, 255, 255)):
    cv2.putText(img, msg, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, msg, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, cor, 1, cv2.LINE_AA)


# ============================================================
#                        PROGRAMA
# ============================================================
class Jogo:
    def __init__(self, largura, altura):
        self.largura, self.altura = largura, altura
        self.boneco = Boneco(largura / 2, altura / 2)
        self.raios, self.meteoros, self.particulas, self.ondas, self.flashes = [], [], [], [], []
        self.arduino = ArduinoEfeitos()
        self.ultimo_poder = {"raio": 0, "meteoro": 0, "luz": 0, "soco": 0, "misseis": 0}
        self.flutuando = False
        self.misseis = []
        self.ironman = False           # Modo Homem de Ferro ligado?
        self.lasers_desenho = []       # Lasers deste frame: (inicio, fim, acertou)
        self.aviso = ("", 0, (255, 255, 255))   # Mensagem grande no meio da tela: (texto, até quando, cor)

    def mensagem(self, texto_aviso, cor=(255, 255, 255), duracao=1.5):
        self.aviso = (texto_aviso, agora() + duracao, cor)

    # ---------- PODERES DE VOZ ----------
    def chuva_de_misseis(self):
        if not self.pode("misseis", 1.5):
            return
        for n in range(QUANTIDADE_MISSEIS):
            x = random.uniform(self.largura * 0.05, self.largura * 0.95)
            self.misseis.append(Missil(x, n * 0.25, random.randrange(len(self.boneco.pos))))
        self.mensagem("MISSEIS!", (0, 0, 255))
        self.arduino.acionar(["led1", "led2"], 0.3)

    def explodir_missil(self, m):
        self.soltar_particulas(m.x, m.y, 45, [(0, 80, 255), (0, 170, 255), (0, 230, 255), (255, 255, 255)], 14, 0.4, 7, 30)
        self.ondas.append(Onda(m.x, m.y, 170, (0, 150, 255), 0.4, 10))
        self.flashes.append(Flash((0, 140, 255), 0.2, 0.2))
        self.boneco.impulso(m.x, m.y, 25, 230, para_cima=8)
        self.boneco.tonto_ate = agora() + 2
        self.arduino.acionar(["led1", "led2", "buzzer"], 0.15)

    def homem_de_ferro(self, ligar=True):
        if ligar == self.ironman:
            return
        self.ironman = ligar
        if ligar:
            self.mensagem("HOMEM DE FERRO ATIVADO!", COR_DOURADO, 2)
            self.flashes.append(Flash((0, 0, 200), 0.35, 0.4))
        else:
            self.mensagem("Armadura desligada", (200, 200, 200))

    def executar_comando(self, comando):
        if comando == "misseis":
            self.chuva_de_misseis()
        elif comando == "ironman":
            self.homem_de_ferro(True)
        elif comando == "desligar":
            self.homem_de_ferro(False)
        elif comando == "raio":
            self.raio()
        elif comando == "meteoro":
            self.meteoro()
        elif comando == "luz":
            self.luz(self.largura / 2, self.altura / 3)

    def processar_lasers(self, lasers):
        """lasers = lista de (x, y, dx, dy): ponta do dedo e direção."""
        self.lasers_desenho = []
        for x0, y0, dx, dy in lasers:
            acerto = self.boneco.acertar_laser(x0, y0, dx, dy, 6)
            if acerto:
                parte, dist = acerto
                fim = (x0 + dx * dist, y0 + dy * dist)
                self.boneco.ant[parte, 0] -= dx * FORCA_LASER       # Empurra na direção do laser
                self.boneco.ant[parte, 1] -= dy * FORCA_LASER
                self.boneco.choque_ate = max(self.boneco.choque_ate, agora() + 0.15)
                self.boneco.tonto_ate = max(self.boneco.tonto_ate, agora() + 1)
                self.soltar_particulas(fim[0], fim[1], 3, [(80, 80, 255), (0, 200, 255), (255, 255, 255)], 9, 0.3, 4, 15)
            else:
                fim = (x0 + dx * 3000, y0 + dy * 3000)
            self.lasers_desenho.append(((x0, y0), fim, acerto is not None))
        if lasers:
            self.arduino.acionar(["led2"], 0.1)

    def pode(self, poder, espera=ESPERA_ENTRE_PODERES):
        if agora() - self.ultimo_poder[poder] < espera:
            return False
        self.ultimo_poder[poder] = agora()
        return True

    def soltar_particulas(self, x, y, qtd, cores, velocidade, grav, tam, vida):
        for _ in range(qtd):
            ang = random.uniform(0, 2 * math.pi)
            v = random.uniform(velocidade * 0.3, velocidade)
            self.particulas.append(Particula(x, y, math.cos(ang) * v, math.sin(ang) * v,
                                             random.randint(vida // 2, vida), random.choice(cores),
                                             random.uniform(tam * 0.5, tam), grav))

    # ---------- PODERES ----------
    def raio(self):
        if not self.pode("raio"):
            return
        b = self.boneco
        x, y = b.pos[0]
        self.raios.append(Raio(x, y))
        b.choque_ate = agora() + 0.9
        b.tonto_ate = agora() + 2.5
        b.impulso(x, y + 40, 12, 200, para_cima=6)
        self.soltar_particulas(x, y, 40, [(255, 255, 255), (255, 220, 120), (255, 180, 80)], 14, 0.4, 5, 25)
        self.ondas.append(Onda(x, y, 160, (255, 200, 120), 0.35, 8))
        self.flashes.append(Flash((255, 230, 200), 0.55, 0.3))
        self.arduino.acionar(["led2", "buzzer"], 0.4)

    def meteoro(self):
        if not self.pode("meteoro"):
            return
        x, y = self.boneco.pos[2]
        self.meteoros.append(Meteoro(x, y, self.largura))
        self.arduino.acionar(["led1"], 0.3)

    def explodir_meteoro(self, m):
        self.soltar_particulas(m.x, m.y, 90, [(0, 80, 255), (0, 160, 255), (0, 220, 255), (40, 40, 200)], 18, 0.5, 9, 40)
        self.soltar_particulas(m.x, m.y, 25, [(60, 60, 60), (90, 90, 90)], 10, 0.6, 7, 50)   # Pedrinhas
        self.ondas.append(Onda(m.x, m.y, 260, (0, 140, 255), 0.5, 14))
        self.flashes.append(Flash((0, 120, 255), 0.45, 0.35))
        self.boneco.impulso(m.x, m.y, 40, 320, para_cima=12)
        self.boneco.tonto_ate = agora() + 2.5
        self.arduino.acionar(["led1", "led2", "buzzer"], 0.5)

    def luz(self, x, y):
        if not self.pode("luz"):
            return
        self.flashes.append(Flash((255, 255, 255), 0.95, 1.1))
        self.ondas.append(Onda(x, y, max(self.largura, self.altura) * 1.2, (255, 255, 255), 0.9, 40))
        self.ondas.append(Onda(x, y, max(self.largura, self.altura) * 0.7, (255, 255, 230), 0.6, 20))
        self.soltar_particulas(x, y, 120, [(255, 255, 255), (230, 245, 255), (200, 230, 255)], 26, 0.0, 6, 45)
        self.boneco.impulso(x, y, 45, 2000, para_cima=10)
        self.boneco.tonto_ate = agora() + 2.5
        self.arduino.acionar(["led1", "led2", "buzzer"], 0.8)

    # ---------- ATUALIZAR E DESENHAR ----------
    def soco(self, x, y, velocidade):
        """Pancada rápida do seu corpo: faíscas + onda + boneco tonto."""
        if not self.pode("soco", 0.15):
            return
        qtd = int(min(40, 10 + velocidade))
        self.soltar_particulas(x, y, qtd, [(255, 255, 255), (0, 230, 255), (0, 160, 255)], 8 + velocidade * 0.3, 0.3, 4, 18)
        self.ondas.append(Onda(x, y, 40 + velocidade * 3, (0, 220, 255), 0.25, 6))
        if velocidade > VELOCIDADE_SOCO * 1.8:
            self.boneco.tonto_ate = agora() + 1.5
        self.arduino.acionar(["buzzer"], 0.08)

    def atualizar(self, presos, dedos, segmentos=(), flutuar=False, lasers=()):
        self.flutuando = flutuar
        self.processar_lasers(lasers)
        impactos = self.boneco.atualizar(self.largura, self.altura, presos, dedos, segmentos, flutuar)
        for x, y, velocidade in impactos:
            if velocidade >= VELOCIDADE_SOCO:
                self.soco(x, y, velocidade)
        for m in self.misseis[:]:
            if m.ativo():
                if random.random() < 0.7:     # Fumaça
                    tx, ty = m.traseira()
                    self.soltar_particulas(tx, ty, 1, [(90, 90, 90), (120, 120, 120)], 1.5, -0.05, 6, 25)
            if m.atualizar(self.boneco, self.altura):
                self.misseis.remove(m)
                self.explodir_missil(m)
        for m in self.meteoros[:]:
            if m.atualizar(self.altura):
                self.meteoros.remove(m)
                self.explodir_meteoro(m)
        self.particulas = [p for p in self.particulas if p.atualizar()]
        self.raios = [r for r in self.raios if r.vivo()]
        self.ondas = [o for o in self.ondas if o.vivo()]
        self.flashes = [f for f in self.flashes if f.vivo()]
        self.arduino.atualizar()

    def desenhar(self, img):
        camada = np.zeros_like(img)   # Camada de brilho (soma luz na imagem)
        if self.flutuando:            # Aura roxa da antigravidade
            cx, cy = self.boneco.pos[2]
            pulso = 0.75 + 0.25 * math.sin(agora() * 8)
            r = int(120 * ESCALA_BONECO * pulso)
            cv2.circle(camada, (int(cx), int(cy - 30)), r, (110, 40, 90), -1, cv2.LINE_AA)
            cv2.circle(camada, (int(cx), int(cy - 30)), r, (255, 120, 200), 3, cv2.LINE_AA)
            if random.random() < 0.5:
                self.soltar_particulas(cx + random.uniform(-60, 60), cy + 80, 1, [(255, 150, 220), (255, 220, 255)], 3, -0.15, 4, 30)
        self.boneco.desenhar(img)
        for m in self.meteoros:
            m.desenhar_fogo(camada)
        for m in self.misseis:
            m.desenhar_fogo(camada)
        for (x0, y0), (x1, y1), acertou in self.lasers_desenho:   # Laser do Homem de Ferro
            a, b = (int(x0), int(y0)), (int(x1), int(y1))
            cv2.line(camada, a, b, (0, 0, 170), 16, cv2.LINE_AA)
            cv2.line(camada, a, b, (60, 60, 255), 7, cv2.LINE_AA)
            cv2.line(camada, a, b, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.circle(camada, a, 14, (80, 80, 255), -1, cv2.LINE_AA)
            if acertou:
                cv2.circle(camada, b, random.randint(14, 22), (100, 180, 255), -1, cv2.LINE_AA)
        for r in self.raios:
            r.desenhar(camada)
        for o in self.ondas:
            o.desenhar(camada)
        for p in self.particulas:
            p.desenhar(camada)
        img = cv2.add(img, camada)
        for m in self.meteoros:          # Pedra por cima do brilho, para aparecer
            m.desenhar_pedra(img)
        for m in self.misseis:
            m.desenhar_corpo(img)
        texto_aviso, ate, cor = self.aviso
        if texto_aviso and agora() < ate:  # Mensagem grande no meio da tela
            tam = cv2.getTextSize(texto_aviso, cv2.FONT_HERSHEY_DUPLEX, 1.6, 3)[0][0]
            x = (self.largura - tam) // 2
            cv2.putText(img, texto_aviso, (x, 170), cv2.FONT_HERSHEY_DUPLEX, 1.6, (0, 0, 0), 8, cv2.LINE_AA)
            cv2.putText(img, texto_aviso, (x, 170), cv2.FONT_HERSHEY_DUPLEX, 1.6, cor, 3, cv2.LINE_AA)
        for f in self.flashes:
            img = f.aplicar(img)
        return img


def main():
    baixar_modelo("hand_landmarker.task",
                  "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task")
    baixar_modelo("face_landmarker.task",
                  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task")

    detector_maos = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path="hand_landmarker.task"),
        running_mode=vision.RunningMode.VIDEO, num_hands=2))
    detector_rosto = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path="face_landmarker.task"),
        running_mode=vision.RunningMode.VIDEO, num_faces=1))
    detector_corpo = None
    if USAR_CORPO:
        nome_corpo = f"pose_landmarker_{MODELO_CORPO}.task"
        baixar_modelo(nome_corpo, "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
                                  f"pose_landmarker_{MODELO_CORPO}/float16/latest/{nome_corpo}")
        detector_corpo = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=nome_corpo),
            running_mode=vision.RunningMode.VIDEO, num_poses=1))

    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, LARGURA_CAMERA)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTURA_CAMERA)

    ret, frame = cap.read()
    if not ret:
        print("Não consegui abrir a câmera.")
        return
    altura, largura = frame.shape[:2]
    jogo = Jogo(largura, altura)
    voz = OuvinteVoz()

    maos = {}                                         # Estado de cada mão (pinça e o que está segurando)
    olhos = {"direito": {"desde": None, "armado": True},
             "esquerdo": {"desde": None, "armado": True}}
    boca_armada = True
    ultimo_ts = 0
    corpo_suave = None                                # Posição suavizada dos 33 pontos do corpo
    braco_levantado = {"direito": False, "esquerdo": False}

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            imagem_mp = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            ts = max(int(agora() * 1000), ultimo_ts + 1)
            ultimo_ts = ts

            res_maos = detector_maos.detect_for_video(imagem_mp, ts)
            res_rosto = detector_rosto.detect_for_video(imagem_mp, ts)

            # ================= MÃOS =================
            presos, dedos, desenho_maos, vistas, lasers = {}, [], [], set(), []
            for i, mao in enumerate(res_maos.hand_landmarks):
                nome = res_maos.handedness[i][0].category_name if res_maos.handedness else str(i)
                if nome in vistas:
                    nome += str(i)
                vistas.add(nome)
                pts = [(p.x * largura, p.y * altura) for p in mao]
                st = maos.setdefault(nome, {"pinca": False, "preso": None})

                tamanho_mao = math.dist(pts[0], pts[9]) or 1
                pinca = math.dist(pts[4], pts[8]) / tamanho_mao
                st["pinca"] = pinca < (LIMITE_PINCA * 1.3 if st["pinca"] else LIMITE_PINCA)
                cx, cy = (pts[4][0] + pts[8][0]) / 2, (pts[4][1] + pts[8][1]) / 2

                if st["pinca"]:
                    if st["preso"] is None:
                        idx, d = jogo.boneco.mais_proximo(cx, cy)
                        if d < RAIO_PEGAR and idx not in presos:
                            st["preso"] = idx
                    if st["preso"] is not None:
                        presos[st["preso"]] = (cx, cy)
                else:
                    st["preso"] = None
                    dedos.extend(pts[j] for j in (4, 8, 12, 16, 20))

                # LASER do Homem de Ferro: indicador reto
                if jogo.ironman and not st["pinca"]:
                    caminho = math.dist(pts[5], pts[6]) + math.dist(pts[6], pts[7]) + math.dist(pts[7], pts[8])
                    retidao = math.dist(pts[5], pts[8]) / (caminho or 1)     # 1.0 = dedo perfeitamente reto
                    limite = DEDO_RETO - 0.04 if st.get("laser") else DEDO_RETO
                    atira = retidao > limite and math.dist(pts[5], pts[8]) > tamanho_mao * 0.5
                    if EXIGIR_ARMINHA:   # Dedo médio dobrado (ponta mais perto do pulso que a junta)
                        atira = atira and math.dist(pts[12], pts[0]) < math.dist(pts[10], pts[0])
                    st["laser"] = atira
                    if atira:
                        dx, dy = pts[8][0] - pts[5][0], pts[8][1] - pts[5][1]
                        n = math.hypot(dx, dy) or 1
                        dx, dy = dx / n, dy / n
                        if "dir" in st:                                    # Suaviza a mira (menos tremida)
                            dx, dy = st["dir"][0] * 0.5 + dx * 0.5, st["dir"][1] * 0.5 + dy * 0.5
                            n = math.hypot(dx, dy) or 1
                            dx, dy = dx / n, dy / n
                        st["dir"] = (dx, dy)
                        lasers.append((pts[8][0], pts[8][1], dx, dy))
                else:
                    st["laser"] = False
                desenho_maos.append((pts, st, (cx, cy)))

            for nome in list(maos):           # Mão saiu da tela: solta o boneco
                if nome not in vistas:
                    del maos[nome]

            # ================= ROSTO =================
            valores = None
            if res_rosto.face_landmarks:
                face = res_rosto.face_landmarks[0]
                e = {"direito": ear(face, OLHO_DIREITO), "esquerdo": ear(face, OLHO_ESQUERDO)}
                boca = abertura_boca(face)
                valores = (e["direito"], e["esquerdo"], boca)

                for lado, outro in (("direito", "esquerdo"), ("esquerdo", "direito")):
                    st = olhos[lado]
                    piscando = e[lado] < LIMITE_OLHO_FECHADO and (e[outro] - e[lado]) > DIFERENCA_PISCADA
                    if piscando:
                        if st["desde"] is None:
                            st["desde"] = agora()
                        if st["armado"] and agora() - st["desde"] >= TEMPO_PISCADA:
                            st["armado"] = False
                            if lado == "direito":
                                jogo.raio()
                            else:
                                jogo.meteoro()
                    else:
                        st["desde"] = None
                        if e[lado] >= LIMITE_OLHO_FECHADO:
                            st["armado"] = True       # Abriu o olho: pronto para a próxima

                if boca > LIMITE_BOCA and boca_armada:
                    boca_armada = False
                    bx = (face[BOCA_CIMA].x + face[BOCA_BAIXO].x) / 2 * largura
                    by = (face[BOCA_CIMA].y + face[BOCA_BAIXO].y) / 2 * altura
                    jogo.luz(bx, by)
                elif boca < LIMITE_BOCA * 0.7:
                    boca_armada = True

            # ================= CORPO =================
            segmentos, desenho_corpo = [], None
            if detector_corpo is not None:
                res_corpo = detector_corpo.detect_for_video(imagem_mp, ts)
                if res_corpo.pose_landmarks:
                    lm = res_corpo.pose_landmarks[0]
                    novo = np.array([[p.x * largura, p.y * altura] for p in lm])
                    vis = np.array([(p.visibility or 0) >= VISIBILIDADE_MINIMA for p in lm])

                    if corpo_suave is None:
                        corpo_ant = novo.copy()
                        corpo_suave = novo.copy()
                    else:
                        corpo_ant = corpo_suave.copy()
                        corpo_suave = corpo_suave * SUAVIZAR_CORPO + novo * (1 - SUAVIZAR_CORPO)
                    vel_corpo = corpo_suave - corpo_ant           # Velocidade de cada ponto (pixels por frame)

                    ombros = math.dist(corpo_suave[11], corpo_suave[12]) if vis[11] and vis[12] else 150
                    raio = max(12.0, ombros * GROSSURA_CORPO)

                    for a, b in COLISAO_CORPO:
                        if vis[a] and vis[b]:
                            segmentos.append((corpo_suave[a], corpo_suave[b], vel_corpo[a], vel_corpo[b], raio))
                    if vis[0]:                                    # Cabeça (uma bola no nariz)
                        segmentos.append((corpo_suave[0], corpo_suave[0], vel_corpo[0], vel_corpo[0], ombros * 0.35))

                    # Braços levantados (do seu código, já corrigido)
                    for lado, b in BRACOS.items():
                        o, p = b["ombro"], b[PARTE_DO_BRACO]
                        if vis[o] and vis[p]:
                            dif = (corpo_suave[o][1] - corpo_suave[p][1]) / altura   # Positivo = acima do ombro
                            if not braco_levantado[lado] and dif > MARGEM_BRACO:
                                braco_levantado[lado] = True
                            elif braco_levantado[lado] and dif < -MARGEM_BRACO:
                                braco_levantado[lado] = False
                        else:
                            braco_levantado[lado] = False
                    desenho_corpo = (corpo_suave.copy(), vis, raio)
                else:
                    corpo_suave = None
                    braco_levantado = {"direito": False, "esquerdo": False}

            for lado, b in BRACOS.items():
                jogo.arduino.definir_fixo(b["led"], braco_levantado[lado])
            flutuar = braco_levantado["direito"] and braco_levantado["esquerdo"]

            # ================= ATUALIZA E DESENHA =================
            for comando in voz.pegar_comandos():                 # Comandos de voz
                jogo.executar_comando(comando)
            jogo.atualizar(presos, dedos, segmentos, flutuar, lasers)

            if MOSTRAR_CORPO and desenho_corpo is not None:
                pts, vis, raio = desenho_corpo
                levantados = set()
                for lado, b in BRACOS.items():
                    if braco_levantado[lado]:
                        levantados |= {b["ombro"], b["cotovelo"], b["punho"], b["punho"] + 4}
                area = frame.copy()
                for a, b in COLISAO_CORPO:                        # Área que bate no boneco (transparente)
                    if vis[a] and vis[b]:
                        cv2.line(area, tuple(map(int, pts[a])), tuple(map(int, pts[b])), COR_CORPO, int(raio * 2), cv2.LINE_AA)
                frame = cv2.addWeighted(area, 0.25, frame, 0.75, 0)
                for a, b in COLISAO_CORPO:                        # Esqueleto
                    if vis[a] and vis[b]:
                        cor = COR_BRACO_LEVANTADO if (a in levantados and b in levantados) else COR_CORPO
                        cv2.line(frame, tuple(map(int, pts[a])), tuple(map(int, pts[b])), cor, 3, cv2.LINE_AA)

            # Armadura do Homem de Ferro nos braços
            if jogo.ironman and desenho_corpo is not None:
                pts, vis, raio = desenho_corpo
                grossura = max(10, int(raio * 1.4))
                for a, b in ((11, 13), (13, 15), (12, 14), (14, 16)):
                    if vis[a] and vis[b]:
                        pa, pb = tuple(map(int, pts[a])), tuple(map(int, pts[b]))
                        cv2.line(frame, pa, pb, COR_ARMADURA, grossura, cv2.LINE_AA)
                        cv2.line(frame, pa, pb, COR_DOURADO, max(2, grossura // 5), cv2.LINE_AA)   # Faixa dourada
                for i in (11, 12, 13, 14):                         # Juntas douradas
                    if vis[i]:
                        cv2.circle(frame, tuple(map(int, pts[i])), grossura // 2 + 2, COR_DOURADO, -1, cv2.LINE_AA)
                for i in (15, 16):                                 # Propulsor no pulso
                    if vis[i]:
                        cv2.circle(frame, tuple(map(int, pts[i])), grossura // 2 + 4, COR_ARMADURA, -1, cv2.LINE_AA)
                        cv2.circle(frame, tuple(map(int, pts[i])), grossura // 3, (255, 240, 200), -1, cv2.LINE_AA)

            if MOSTRAR_MAOS or jogo.ironman:
                for pts, st, (cx, cy) in desenho_maos:
                    p = [(int(x), int(y)) for x, y in pts]
                    for a, b in ESQUELETO_MAO:
                        if jogo.ironman:                           # Luva vermelha e dourada
                            cv2.line(frame, p[a], p[b], COR_ARMADURA, 9, cv2.LINE_AA)
                            cv2.line(frame, p[a], p[b], COR_DOURADO, 2, cv2.LINE_AA)
                        else:
                            cv2.line(frame, p[a], p[b], COR_MAO, 2, cv2.LINE_AA)
                    cor = COR_PINCA if st["pinca"] else COR_MAO
                    cv2.circle(frame, (int(cx), int(cy)), 14, cor, -1 if st["preso"] is not None else 2, cv2.LINE_AA)

            frame = jogo.desenhar(frame)

            texto(frame, "Pinca: pega | Olho DIREITO: raio | Olho ESQUERDO: meteoro | Boca: luz", 10, 25)
            texto(frame, "Corpo: empurra e soca o boneco | DOIS bracos para cima: boneco flutua", 10, 50, 0.55)
            texto(frame, "Voz: 'misseis' | 'homem de ferro' (indicador reto = laser) | 'desligar'", 10, 75, 0.55)
            texto(frame, "Teclas: 1 raio  2 meteoro  3 luz  4 misseis  5 homem de ferro  R reseta  ESC sai", 10, 100, 0.5)
            cor_voz = (0, 255, 0) if voz.status == "Voz: ouvindo" else (0, 200, 255)
            texto(frame, voz.status, largura - 330, altura - 50, 0.55, cor_voz)
            if voz.ouvido and agora() - voz.ouvido_quando < 2:
                texto(frame, f'Ouvi: "{voz.ouvido}"', largura - 330, altura - 22, 0.6, (255, 255, 0))
            if detector_corpo is not None:
                for n, lado in enumerate(("direito", "esquerdo")):
                    ligado = braco_levantado[lado]
                    texto(frame, f"Braco {lado}: {'ON' if ligado else 'OFF'}", largura - 230, 30 + n * 28, 0.6,
                          (0, 255, 0) if ligado else (0, 0, 255))
                if flutuar:
                    texto(frame, "ANTIGRAVIDADE!", largura // 2 - 120, 120, 1.1, (255, 150, 255))
            if MOSTRAR_VALORES:
                if valores:
                    texto(frame, f"Olho D: {valores[0]:.2f}  Olho E: {valores[1]:.2f}  "
                                 f"(fechado < {LIMITE_OLHO_FECHADO})   Boca: {valores[2]:.2f} (aberta > {LIMITE_BOCA})",
                          10, altura - 20, 0.55, (0, 255, 255))
                else:
                    texto(frame, "Rosto nao detectado", 10, altura - 20, 0.6, (0, 255, 255))

            cv2.imshow("Boneco dos Poderes", frame)

            tecla = cv2.waitKey(1) & 0xFF
            if tecla == 27:
                break
            elif tecla == ord("1"):
                jogo.raio()
            elif tecla == ord("2"):
                jogo.meteoro()
            elif tecla == ord("3"):
                jogo.luz(largura / 2, altura / 3)
            elif tecla == ord("4"):
                jogo.chuva_de_misseis()
            elif tecla == ord("5"):
                jogo.homem_de_ferro(not jogo.ironman)
            elif tecla in (ord("r"), ord("R")):
                jogo.boneco.criar(largura / 2, altura / 2)
    finally:
        jogo.arduino.fechar()
        detector_maos.close()
        detector_rosto.close()
        if detector_corpo is not None:
            detector_corpo.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
