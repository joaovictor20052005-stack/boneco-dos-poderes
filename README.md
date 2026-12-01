# 🦸 Boneco dos Poderes

Jogo interativo em **Python** controlado pelo **corpo, pelo rosto e pela voz**. Não precisa de mouse, teclado nem controle. A webcam acompanha suas **mãos, rosto e corpo inteiro** em tempo real, e o microfone reconhece **comandos de voz em português**. Com isso você pega, joga, empurra e solta poderes em um boneco que tem **física de verdade**.

> 🚧 **Status:** em desenvolvimento. As funções principais já funcionam. Veja os [próximos passos](#-próximos-passos).

<!-- Coloque aqui um GIF ou vídeo do jogo funcionando, por exemplo:
![Demonstração](demo.gif)
-->

## ✨ Como se joga

### 🖐️ Mãos
| Gesto | O que acontece |
|---|---|
| **Pinça** (polegar + indicador) perto do boneco | **Pega**, puxa e **joga** o boneco |
| **Mão aberta** | Empurra o boneco com as pontas dos dedos |

### 😉 Rosto
| Gesto | O que acontece |
|---|---|
| Piscar o **olho direito** | ⚡ Cai um **raio** no boneco |
| Piscar o **olho esquerdo** | ☄️ Cai um **meteoro** no boneco |
| **Abrir a boca** | 💥 **Explosão de luz** branca |

### 🕺 Corpo
| Gesto | O que acontece |
|---|---|
| Braços, pernas, tronco e cabeça | **Empurram** o boneco. Movimento rápido vira **soco** ou **chute**, com faíscas |
| **Dois braços levantados** | 🪐 **Antigravidade**: o boneco flutua |

### 🎙️ Voz (offline, em português)
| Fale | O que acontece |
|---|---|
| **"mísseis"** | 🚀 Chuva de **mísseis teleguiados** que perseguem o boneco |
| **"homem de ferro"** | 🤖 **Modo armadura**: braços e luvas de armadura, e **laser** sai do dedo indicador quando ele fica reto |
| **"desligar"** | Tira a armadura |
| **"raio"**, **"meteoro"**, **"luz"** | Os mesmos poderes do rosto |

### ⌨️ Teclas de teste
`1` raio · `2` meteoro · `3` luz · `4` mísseis · `5` armadura · `R` reseta o boneco · `ESC` sai

## 🛠️ Tecnologias e conceitos

- **Python 3**
- **MediaPipe** (Google), visão computacional com 3 modelos rodando ao mesmo tempo:
  - **Hand Landmarker**: 21 pontos de cada mão (pinça, dedo reto para o laser)
  - **Face Landmarker**: 478 pontos do rosto. A **piscada** é detectada com **EAR (Eye Aspect Ratio)** e a boca aberta com a proporção da boca.
  - **Pose Landmarker**: 33 pontos do corpo (colisão, soco e braços levantados)
- **Vosk**: **reconhecimento de voz offline** em português, com **gramática restrita** às palavras de comando (mais preciso)
- **Threads**: a voz roda em **paralelo** e não trava a câmera
- **OpenCV**: webcam, desenho e efeitos visuais (partículas, ondas de choque, flashes, brilho)
- **NumPy**: cálculos vetoriais
- **Física Verlet com restrições**: o boneco tem ossos de tamanho fixo, gravidade, atrito e colisão com o seu corpo
- **Mísseis teleguiados**: perseguição com ângulo de curva limitado
- **pyFirmata2** (opcional): LEDs e buzzer no **Arduino** acendem com os poderes e com os braços levantados

## ▶️ Como rodar

```bash
pip install -r requirements.txt
python boneco_dos_poderes.py
```

Na primeira vez, o programa baixa sozinho:
- os modelos do MediaPipe (`hand_landmarker.task`, `face_landmarker.task`, `pose_landmarker_lite.task`)
- o modelo de voz em português do Vosk (`vosk-model-small-pt-0.3`, uns 30 MB)

> Precisa de **webcam** e, para os comandos de voz, de **microfone**.

## 🔌 Arduino (opcional)

Mude `USAR_ARDUINO = True` e ajuste a `PORTA` (ex.: `"COM3"`).

- **LED 1 → pino 12** (braço esquerdo e poderes)
- **LED 2 → pino 13** (braço direito e poderes)
- **Buzzer → pino 5**

No Arduino IDE, envie **Arquivo → Exemplos → Firmata → StandardFirmata** para a placa.

## ⚙️ Configurações

No começo do arquivo há uma área **CONFIGURAÇÕES** com tudo ajustável: tamanho e física do boneco, sensibilidade da piscada e da boca, força dos socos, palavras de voz, quantidade de mísseis, força do laser e pinos do Arduino.

> Dica: com `MOSTRAR_VALORES = True`, a tela mostra os valores dos olhos e da boca em tempo real, o que ajuda a calibrar os limites para o seu rosto.

## 🚀 Próximos passos

- [ ] Vídeo de demonstração no README
- [ ] Separar o código em arquivos (boneco, efeitos, voz, detecção)
- [ ] Placar ou modo desafio
- [ ] Mais comandos de voz

## 👤 Autor

**João Victor Fabiano do Nascimento**: [LinkedIn](https://www.linkedin.com/in/joao-victor-fabiano-do-nascimento-48a582348)
