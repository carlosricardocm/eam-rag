# Memorias Asociativas Entrópicas (EAM) vectorizadas, con los dos criterios para puntuar un cue:
# familiaridad y log-verosimilitud.
#
# Basado en dimex/associative.py (Pineda, Fuentes y Morales; archivo original de Raul
# Peralta-Lozada, Apache 2.0) y en familiarity del associative.py de la raíz del proyecto.
# MemoryBank guarda K memorias apiladas en un tensor R[K, m, n] (una memoria por obra) para
# evaluar un cue contra todas a la vez.
#
#   - register      : abstracción R <- R + r_io (cuenta cada valor registrado en su celda)
#   - familiarity   : sum_j log(W_j + eps),     W_j = sum_i R[i, j] G(i, v_j) M / N_k
#   - log_likelihood: mean_j log(sum_i R[i, j] G(i, v_j) / N_k + eps)
#   - certainty     : c_j = 1 - e_j / log2(m), e_j la entropía de la columna j (no depende del cue)
#
# G es una gaussiana de ancho sigma * m centrada en el valor v_j del cue en el rasgo j, N_k los
# vectores registrados en la memoria k y M el máximo de N_k entre las memorias.

import numpy as np


class MemoryBank:
    def __init__(self, num_memories: int, n: int, m: int, sigma: float = 0.3):
        """
        num_memories: K, número de memorias (una por obra).
        n: tamaño del dominio (rasgos; 1024 para SONAR).
        m: tamaño del rango (niveles de cuantización).
        sigma: ancho de la gaussiana G, como fracción de m.
        """
        self.K, self.n, self.m = num_memories, n, m
        self.sigma = sigma
        self.relation = np.zeros((self.K, m, n), dtype=np.uint16)
        self.counts = np.zeros(self.K, dtype=np.int64)

    def register(self, k: int, vectors):
        """Registra (abstrae) uno o varios vectores, con valores enteros en [0, m), en la memoria k."""
        v = np.atleast_2d(np.asarray(vectors, dtype=np.int64))
        if v.shape[1] != self.n or v.min() < 0 or v.max() >= self.m:
            raise ValueError(f'Se esperaban vectores de {self.n} rasgos con valores en [0, {self.m})')
        add = np.zeros((self.m, self.n), dtype=np.int64)
        np.add.at(add, (v, np.broadcast_to(np.arange(self.n), v.shape)), 1)
        r = self.relation[k] + add
        if r.max() > np.iinfo(self.relation.dtype).max:
            raise OverflowError('Demasiados registros para una celda de la memoria')
        self.relation[k] = r
        self.counts[k] += v.shape[0]

    def _gaussian(self, cue):
        """G[i, j] = exp(-(i - v_j)^2 / 2 s^2), s = sigma * m: (m, n).
        Igual a normpdf(i, v_j, sigma * m, scale) del associative.py de la raíz."""
        s = max(self.sigma * self.m, 1e-6)
        idx = np.arange(self.m)
        return np.exp(-((idx[:, None] - np.asarray(cue, dtype=np.int64)[None, :]) ** 2) / (2.0 * s * s))

    def _w(self, cue):
        """sum_i R[k, i, j] G(i, v_j) para cada memoria k y rasgo j: (K, n)."""
        return np.einsum('kij,ij->kj', self.relation, self._gaussian(cue), dtype=np.float64)

    def familiarity(self, cue, eps=0.01):
        """Familiaridad del cue para cada memoria: (K,).

          0. peso_k   = M / N_k                           (N_k: registros de la memoria k;
                                                          M: máximo de N_k entre las memorias;
                                                          memoria sin registros -> peso 0)
          1. p[i, j]  = R[i, j] * peso_k                  (conteos llevados a M registros)
          2. W_j      = sum_i p[i, j] G(i, v_j)
          3. familiaridad = sum_j log(W_j + eps)          (castiga W_j ~ 0 con log(eps))
        Como W_j = M f_j, con f_j la fracción de registros cerca del cue, ordena igual que
        log_likelihood con épsilon eps / M."""
        M = self.counts.max()
        weight = np.divide(M, self.counts.astype(np.float64), out=np.zeros(self.K),
                           where=self.counts != 0)                                   # (K,)
        return np.log(self._w(cue) * weight[:, None] + eps).sum(axis=1)

    def certainty(self):
        """Certeza de cada rasgo de cada memoria: (K, n).

          p[i, j] = R[i, j] / sum_i R[i, j]
          e_j     = -sum_i p[i, j] log2 p[i, j]
          c_j     = 1 - e_j / log2(m)
        1 = todos los registros en un valor; 0 = repartidos parejo entre los m valores."""
        rel = self.relation.astype(np.float64)
        denominator = rel.sum(axis=1, keepdims=True)
        p = np.divide(rel, denominator, out=np.zeros_like(rel), where=(denominator != 0))
        log_p = np.log2(np.where(p == 0.0, 1.0, p))
        e = -np.sum(p * log_p, axis=1)
        max_e = np.log2(self.m)
        return 1.0 - (e / max_e)

    def log_likelihood(self, cue, eps=0.01):
        """mean_j log(sum_i R[i, j] G(i, v_j) / N_k + eps) para cada memoria: (K,).
        Con sigma -> 0, cada rasgo del cue que cae en una celda vacía aporta log(eps) y los
        demás el log de la frecuencia con que la memoria vio ese valor."""
        counts = np.where(self.counts == 0, 1, self.counts)[:, None]
        return np.log(self._w(cue) / counts + eps).mean(axis=1)
