"""Lo común a todos los modos."""
import os

# Antes de cargar numpy: su biblioteca de cálculo (OpenBLAS) crea un hilo por núcleo, y entre cálculo y cálculo
# esos hilos esperan dando vueltas, al 100 %. Aquí las cuentas son pequeñas y con un hilo sobra.
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[_v] = "1"
