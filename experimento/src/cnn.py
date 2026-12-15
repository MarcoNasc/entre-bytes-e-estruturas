"""Xception ColSeq, reimplementada a partir do artigo (Moreira, Moreira e Sales Jr., 2023).
DOI 10.1016/j.cose.2023.103265. Ver ../DECISOES.md (P13 e A14).

Do artigo: 1.024 bytes -> matriz 32 x 32 em ordem sequencial -> cor da paleta Spectral invertida ->
8 x 8 pixels por byte (256 x 256 x 3) -> Xception do Keras com pesos aleatórios -> 1 saída.

O artigo não informa, e aqui foi decidido:
  - escala fixa das cores: o byte 0 é sempre a primeira cor da paleta e o 255, a última;
  - pixels entre 0 e 1.

A rede segue keras.applications.Xception (camadas, preenchimento e inicialização), com o mesmo número
de parâmetros. Única diferença proposital: o momentum do BatchNorm é 0,9, e não 0,99 (padrão do Keras).
Com 0,99 e cerca de 40 lotes por época, as médias do BatchNorm levam umas 18 épocas para acompanhar os
pesos. Até lá a rede erra fora do modo de treino, inclusive nas amostras de treino, e a parada pela
validação interromperia o treino cedo demais. Use bn_momentum=0.01 para repetir o padrão do Keras. A imagem é montada dentro do modelo: ele recebe os mesmos bytes que as RNNs.
"""

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

# As 11 cores da paleta Spectral (ColorBrewer), já invertidas: do azul (byte 0) ao vermelho (byte 255).
SPECTRAL_R = np.array([
    [94, 79, 162], [50, 136, 189], [102, 194, 165], [171, 221, 164], [230, 245, 152], [255, 255, 191],
    [254, 224, 139], [253, 174, 97], [244, 109, 67], [213, 62, 79], [158, 1, 66],
]) / 255.0
IMAGE_SIDE = 32
PIXELS_PER_BYTE = 8


def spectral_table():
    """Cor (RGB entre 0 e 1) de cada um dos 256 valores de byte; igual a seaborn 'Spectral_r'."""
    anchors = np.linspace(0, 1, len(SPECTRAL_R))
    values = np.linspace(0, 1, 256)
    return np.stack([np.interp(values, anchors, SPECTRAL_R[:, c]) for c in range(3)], axis=1)


def batch_norm(channels):
    return nn.BatchNorm2d(channels, eps=1e-3)  # epsilon do Keras; o momentum é definido em XceptionColSeq


def separable(inputs, outputs):
    """Convolução separável do Keras (por canal e depois 1 x 1, sem ativação no meio) + BatchNorm."""
    return nn.Sequential(
        nn.Conv2d(inputs, inputs, 3, padding=1, groups=inputs, bias=False),
        nn.Conv2d(inputs, outputs, 1, bias=False),
        batch_norm(outputs),
    )


def max_pool_same(x):
    """Max pooling 3 x 3, passo 2, com o preenchimento 'same' do Keras (assimétrico em lados pares)."""
    pads = []
    for size in (x.shape[3], x.shape[2]):
        total = max((-(-size // 2) - 1) * 2 + 3 - size, 0)
        pads += [total // 2, total - total // 2]
    return F.max_pool2d(F.pad(x, pads, value=float("-inf")), 3, stride=2)


class DownBlock(nn.Module):
    def __init__(self, inputs, middle, outputs, first_relu=True):
        super().__init__()
        self.shortcut = nn.Sequential(nn.Conv2d(inputs, outputs, 1, stride=2, bias=False), batch_norm(outputs))
        self.first_relu = first_relu
        self.conv1 = separable(inputs, middle)
        self.conv2 = separable(middle, outputs)

    def forward(self, x):
        y = F.relu(x) if self.first_relu else x
        y = self.conv2(F.relu(self.conv1(y)))
        return max_pool_same(y) + self.shortcut(x)


class MiddleBlock(nn.Module):
    def __init__(self, channels=728):
        super().__init__()
        self.convs = nn.ModuleList(separable(channels, channels) for _ in range(3))

    def forward(self, x):
        y = x
        for conv in self.convs:
            y = conv(F.relu(y))
        return x + y


class XceptionColSeq(nn.Module):
    def __init__(self, bn_momentum=0.1):
        """bn_momentum na convenção do PyTorch: 0,1 equivale a 0,9 no Keras."""
        super().__init__()
        self.register_buffer("colors", torch.tensor(spectral_table(), dtype=torch.float32))
        self.stem = nn.Sequential(
            nn.Conv2d(3, 32, 3, stride=2, bias=False), batch_norm(32), nn.ReLU(),
            nn.Conv2d(32, 64, 3, bias=False), batch_norm(64), nn.ReLU(),
        )
        self.blocks = nn.Sequential(
            DownBlock(64, 128, 128, first_relu=False),
            DownBlock(128, 256, 256),
            DownBlock(256, 728, 728),
            *[MiddleBlock() for _ in range(8)],
            DownBlock(728, 728, 1024),
        )
        self.exit = nn.Sequential(separable(1024, 1536), nn.ReLU(), separable(1536, 2048), nn.ReLU())
        self.classifier = nn.Linear(2048, 1)
        for module in self.modules():
            if isinstance(module, (nn.Conv2d, nn.Linear)):
                nn.init.xavier_uniform_(module.weight)  # Glorot uniforme, padrão do Keras
                if module.bias is not None:
                    nn.init.zeros_(module.bias)
            elif isinstance(module, nn.BatchNorm2d):
                module.momentum = bn_momentum
        self.to(memory_format=torch.channels_last)

    def to_image(self, x):
        """(B, 1024) bytes inteiros -> (B, 3, 256, 256)."""
        image = self.colors[x].permute(0, 2, 1).reshape(-1, 3, IMAGE_SIDE, IMAGE_SIDE)
        return image.repeat_interleave(PIXELS_PER_BYTE, 2).repeat_interleave(PIXELS_PER_BYTE, 3)

    def forward(self, x):
        image = self.to_image(x).contiguous(memory_format=torch.channels_last)
        # Precisão mista na GPU: só acelera o treino.
        with torch.autocast(x.device.type, dtype=torch.bfloat16, enabled=x.device.type == "cuda"):
            features = self.exit(self.blocks(self.stem(image))).mean(dim=(2, 3))
        return self.classifier(features.float()).squeeze(1)


class SmallColSeqCNN(nn.Module):
    """CNN pequena sobre a mesma imagem colorida (A16), com tamanho parecido com o das redes recorrentes.

    Pergunta que ela responde: a vantagem da Xception vem de tratar os bytes como imagem ou do tamanho?
    Usa um pixel por byte (32 x 32 x 3): a ampliação para 8 x 8 pixels repete a mesma cor e não traz
    informação nova. Cinco convoluções 3 x 3 com BatchNorm e ReLU, duas reduções por max pooling e a
    média espacial antes da saída. Arquitetura fixada antes de rodar, sem ajuste.
    """

    CHANNELS = (16, 16, 32, 32, 64)

    def __init__(self):
        super().__init__()
        self.register_buffer("colors", torch.tensor(spectral_table(), dtype=torch.float32))
        layers, inputs = [], 3
        for i, outputs in enumerate(self.CHANNELS):
            layers += [nn.Conv2d(inputs, outputs, 3, padding=1, bias=False), nn.BatchNorm2d(outputs), nn.ReLU()]
            if i in (1, 3):
                layers.append(nn.MaxPool2d(2))  # 32 -> 16 -> 8
            inputs = outputs
        self.features = nn.Sequential(*layers)
        self.classifier = nn.Linear(inputs, 1)

    def forward(self, x):
        image = self.colors[x].permute(0, 2, 1).reshape(-1, 3, IMAGE_SIDE, IMAGE_SIDE)
        return self.classifier(self.features(image).mean(dim=(2, 3))).squeeze(1)


class GridCNN(nn.Module):
    """A mesma CNN pequena em duas disposições dos bytes, para separar "imagem" de "convolução" (A46).

    layout "2d": igual à SmallColSeqCNN, mas com length/32 linhas (32 x 32 para 1.024 bytes; 40 x 32 para os
                 1.280 bytes alinhados): convoluções 3 x 3 e max pooling 2 x 2.
    layout "1d": os mesmos bytes como uma sequência de comprimento length: convoluções de 9 bytes e max pooling
                 de 4 (o mesmo número de pesos por filtro, e a mesma redução de 16 vezes nas posições).
    As duas usam as mesmas cores por byte, os mesmos canais, a mesma média final e o mesmo número de parâmetros.
    """

    CHANNELS = SmallColSeqCNN.CHANNELS

    def __init__(self, layout="2d", length=1024):
        super().__init__()
        if layout not in ("2d", "1d"):
            raise ValueError("layout must be '2d' or '1d'")
        if length % IMAGE_SIDE:
            raise ValueError(f"length must be a multiple of {IMAGE_SIDE}")
        self.layout, self.length = layout, length
        self.register_buffer("colors", torch.tensor(spectral_table(), dtype=torch.float32))
        conv, norm, pool = ((nn.Conv2d, nn.BatchNorm2d, nn.MaxPool2d) if layout == "2d"
                            else (nn.Conv1d, nn.BatchNorm1d, nn.MaxPool1d))
        kernel, padding, pooling = (3, 1, 2) if layout == "2d" else (9, 4, 4)
        layers, inputs = [], 3
        for i, outputs in enumerate(self.CHANNELS):
            layers += [conv(inputs, outputs, kernel, padding=padding, bias=False), norm(outputs), nn.ReLU()]
            if i in (1, 3):
                layers.append(pool(pooling))
            inputs = outputs
        self.features = nn.Sequential(*layers)
        self.classifier = nn.Linear(inputs, 1)

    def forward(self, x):
        colors = self.colors[x].permute(0, 2, 1)  # (B, 3, L)
        if self.layout == "2d":
            colors = colors.reshape(-1, 3, self.length // IMAGE_SIDE, IMAGE_SIDE)
            return self.classifier(self.features(colors).mean(dim=(2, 3))).squeeze(1)
        return self.classifier(self.features(colors).mean(dim=2)).squeeze(1)
