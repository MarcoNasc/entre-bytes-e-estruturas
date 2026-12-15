"""Classificadores de sequência sobre bytes do cabeçalho PE.

Uma única classe serve a todas as redes recorrentes (RNN, IRNN, LSTM, GRU e as versões
bidirecionais): só a camada recorrente muda, então a comparação fica justa. O Transformer
troca apenas essa camada e mantém a mesma entrada, o mesmo pooling e a mesma saída.
Decisões em ../DECISOES.md (D2, D3, D4).

Fluxo de um lote x com forma (B, L), L = número de bytes:

    bytes --embedding--> (B, L, d) [--convoluções, só nos híbridos--> (B, L, d)] --blocos de c bytes--> (B, L/c, c*d)
          --encoder--> (B, L/c, h) --pooling--> (B, h) --linear--> logit
"""

import torch
import torch.nn as nn

from src.cnn import SmallColSeqCNN, XceptionColSeq


RECURRENT_CELLS = {
    "rnn": nn.RNN,
    "irnn": nn.RNN,
    "lstm": nn.LSTM,
    "gru": nn.GRU,
    "bilstm": nn.LSTM,
    "bigru": nn.GRU,
}
BIDIRECTIONAL_CELLS = {"bilstm", "bigru"}
# Híbridos (A15): duas convoluções sobre os bytes antes da camada recorrente.
CONV_FRONT_MODELS = {"conv_rnn": "rnn", "conv_lstm": "lstm", "conv_gru": "gru"}
MODEL_NAMES = [*RECURRENT_CELLS, "transformer", *CONV_FRONT_MODELS, "cnn_pequena"]
CONV_CHANNELS = 32
CONV_KERNEL = 7
POOLING_MODES = {"last", "max", "mean"}


def initialize_irnn(recurrent, scale=1.0):
    """Inicialização da IRNN (Le, Jaitly e Hinton, 2015): pesos recorrentes na identidade,
    bias zero e pesos de entrada pequenos. No início, cada passo copia o estado anterior
    e soma a entrada, o que preserva o gradiente sem usar portas. Com scale < 1, o estado
    decai um pouco a cada passo, o que reduz o risco de explosão em sequências longas."""
    for name, parameter in recurrent.named_parameters():
        if name.startswith("weight_hh"):
            nn.init.eye_(parameter)
            with torch.no_grad():
                parameter.mul_(scale)
        elif name.startswith("weight_ih"):
            nn.init.normal_(parameter, std=0.001)
        else:
            nn.init.zeros_(parameter)


class RecurrentByteClassifier(nn.Module):
    def __init__(
        self,
        cell="rnn",
        representation="embedding",
        embedding_dim=8,
        chunk_size=16,
        hidden_size=64,
        num_layers=1,
        dropout=0.0,
        pooling="mean",
        recurrent_scale=1.0,  # só a IRNN usa
        conv_front=False,  # só os híbridos usam
    ):
        super().__init__()
        if cell not in MODEL_NAMES:
            raise ValueError(f"cell must be one of: {', '.join(MODEL_NAMES)}")
        if pooling not in POOLING_MODES:
            raise ValueError(f"pooling must be one of: {', '.join(sorted(POOLING_MODES))}")
        if chunk_size < 1:
            raise ValueError("chunk_size must be >= 1")

        self.representation = representation
        self.chunk_size = chunk_size
        self.pooling = pooling
        self.recurrent_scale = recurrent_scale

        # D2: cada byte (0-255) vira um vetor aprendido de tamanho embedding_dim.
        # Na representação "scalar" o byte entra como um único número (0-1).
        if representation == "embedding":
            self.embedding = nn.Embedding(256, embedding_dim)
            features_per_byte = embedding_dim
        elif representation == "scalar":
            self.embedding = None
            features_per_byte = 1
        else:
            raise ValueError("representation must be 'embedding' or 'scalar'")

        # A15: duas convoluções de 7 bytes, com ReLU, que voltam ao tamanho do embedding. Elas acham
        # padrões locais que atravessam a fronteira dos blocos, e a recorrência recebe a mesma entrada.
        self.conv_front = None
        if conv_front:
            if self.embedding is None:
                raise ValueError("conv_front needs representation='embedding'")
            self.conv_front = nn.Sequential(
                nn.Conv1d(embedding_dim, CONV_CHANNELS, CONV_KERNEL, padding=CONV_KERNEL // 2), nn.ReLU(),
                nn.Conv1d(CONV_CHANNELS, embedding_dim, CONV_KERNEL, padding=CONV_KERNEL // 2), nn.ReLU(),
            )

        # D3: cada passo da sequência recebe um bloco de chunk_size bytes consecutivos.
        self.encoder = self.build_encoder(
            cell, features_per_byte * chunk_size, hidden_size, num_layers, dropout
        )
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(hidden_size, 1)

    def build_encoder(self, cell, input_size, hidden_size, num_layers, dropout):
        # Nas bidirecionais, cada sentido tem metade das unidades: a saída concatenada
        # continua com hidden_size valores, como nas demais redes.
        bidirectional = cell in BIDIRECTIONAL_CELLS
        if bidirectional and hidden_size % 2 != 0:
            raise ValueError("hidden_size must be even for bidirectional models")
        options = {"nonlinearity": "relu"} if cell == "irnn" else {}
        recurrent = RECURRENT_CELLS[cell](
            input_size=input_size,
            hidden_size=hidden_size // 2 if bidirectional else hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
            bidirectional=bidirectional,
            **options,
        )
        if cell == "irnn":
            initialize_irnn(recurrent, self.recurrent_scale)
        return recurrent

    def encode(self, x):
        outputs, _ = self.encoder(x)
        return outputs

    def forward(self, x):
        if self.embedding is not None:
            x = self.embedding(x)  # (B, L, d)
        else:
            x = x.unsqueeze(-1)  # (B, L, 1)
        if self.conv_front is not None:
            x = self.conv_front(x.transpose(1, 2)).transpose(1, 2)  # (B, L, d)

        batch_size, length, features = x.shape
        if length % self.chunk_size != 0:
            raise ValueError(
                f"Sequence length {length} is not divisible by chunk_size {self.chunk_size}."
            )
        x = x.reshape(batch_size, length // self.chunk_size, self.chunk_size * features)

        outputs = self.encode(x)  # (B, passos, h)
        pooled = self.pool(outputs)
        return self.classifier(self.dropout(pooled)).squeeze(1)

    def pool(self, outputs):
        # D4: "mean" (padrão) dá ao gradiente acesso direto a todos os passos e foi a
        # melhor na validação com blocos de 16 bytes. Com 1.024 passos de 1 byte, a
        # média era dominada pelos bytes zero. "last" foi instável (ver DECISOES.md).
        if self.pooling == "last":
            return outputs[:, -1, :]
        if self.pooling == "max":
            return outputs.max(dim=1).values
        return outputs.mean(dim=1)


class TransformerEncoder(nn.Module):
    """Encoder pequeno: projeção linear, posição aprendida e camadas de autoatenção."""

    def __init__(self, input_size, hidden_size, num_layers, dropout, max_steps, num_heads=4):
        super().__init__()
        self.projection = nn.Linear(input_size, hidden_size)
        # A atenção não enxerga a ordem: sem a posição, a entrada seria um conjunto de blocos.
        self.position = nn.Parameter(torch.empty(max_steps, hidden_size))
        nn.init.normal_(self.position, std=0.02)
        layer = nn.TransformerEncoderLayer(
            d_model=hidden_size,
            nhead=num_heads,
            dim_feedforward=2 * hidden_size,
            dropout=dropout,
            batch_first=True,
            norm_first=True,  # treina de forma estável sem aquecimento da taxa de aprendizado
        )
        self.layers = nn.TransformerEncoder(
            layer, num_layers, norm=nn.LayerNorm(hidden_size), enable_nested_tensor=False
        )

    def forward(self, x):
        return self.layers(self.projection(x) + self.position[: x.shape[1]])


class TransformerByteClassifier(RecurrentByteClassifier):
    """Mesma entrada, pooling e saída das redes recorrentes, com atenção no lugar da recorrência."""

    def __init__(self, seq_bytes=1024, chunk_size=16, **kwargs):
        self.max_steps = seq_bytes // chunk_size
        super().__init__(cell="transformer", chunk_size=chunk_size, **kwargs)

    def build_encoder(self, cell, input_size, hidden_size, num_layers, dropout):
        return TransformerEncoder(input_size, hidden_size, num_layers, dropout, self.max_steps)

    def encode(self, x):
        return self.encoder(x)


class FieldSequenceClassifier(nn.Module):
    """Rede recorrente sobre os campos interpretados do cabeçalho (A44).

    Cada campo vira um passo da sequência: o valor (já normalizado) multiplica um vetor próprio do campo e
    soma um viés próprio, como o "tokenizador" de colunas do FT-Transformer (Gorishniy et al., 2021). O
    vetor e o viés identificam o campo, então a ordem dos passos é a única informação de sequência.
    O resto é igual às redes sobre bytes: camada recorrente, média dos passos (D4) e camada linear.

    Fluxo de um lote x com forma (B, F), F = número de campos:

        campos --valor * W_f + b_f--> (B, F, d) --encoder--> (B, F, h) --média--> (B, h) --linear--> logit
    """

    def __init__(self, cell="gru", n_fields=41, field_dim=16, hidden_size=64, num_layers=1, dropout=0.0):
        super().__init__()
        if cell not in ("rnn", "lstm", "gru"):
            raise ValueError("cell must be 'rnn', 'lstm' or 'gru'")
        self.scale = nn.Parameter(torch.empty(n_fields, field_dim))
        self.shift = nn.Parameter(torch.zeros(n_fields, field_dim))
        nn.init.normal_(self.scale, std=1.0 / field_dim ** 0.5)
        nn.init.normal_(self.shift, std=0.02)
        options = {"nonlinearity": "relu"} if cell == "irnn" else {}
        self.encoder = RECURRENT_CELLS[cell](
            input_size=field_dim, hidden_size=hidden_size, num_layers=num_layers, batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0, **options)
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(hidden_size, 1)

    def forward(self, x):
        tokens = x.unsqueeze(-1) * self.scale + self.shift  # (B, F, d)
        outputs, _ = self.encoder(tokens)
        return self.classifier(self.dropout(outputs.mean(dim=1))).squeeze(1)


def build_model(model_name, seq_bytes=1024, **kwargs):
    """seq_bytes só é usado pelo Transformer, que precisa saber quantas posições existem.
    A Xception tem arquitetura fixa e ignora as demais opções."""
    model_name = model_name.lower()
    if model_name == "xception":
        if seq_bytes != 1024 or kwargs.get("representation", "embedding") != "embedding":
            raise ValueError("xception needs the 1024 raw bytes (representation 'embedding')")
        return XceptionColSeq()
    if model_name == "cnn_pequena":
        return SmallColSeqCNN()
    if model_name in CONV_FRONT_MODELS:
        return RecurrentByteClassifier(cell=CONV_FRONT_MODELS[model_name], conv_front=True, **kwargs)
    if model_name == "transformer":
        return TransformerByteClassifier(seq_bytes=seq_bytes, **kwargs)
    return RecurrentByteClassifier(cell=model_name, **kwargs)


def count_parameters(model):
    return sum(parameter.numel() for parameter in model.parameters() if parameter.requires_grad)
