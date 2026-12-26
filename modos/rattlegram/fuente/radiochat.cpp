// Puente entre Python (ctypes) y el módem de Rattlegram, de Ahmet Inan <inan@aicodix.de> (licencia en LICENSE).
// Las cabeceras de esta carpeta son las suyas, sin cambios: https://github.com/aicodix/rattlegram
#include <cmath>
#include <cstdint>
#include <cstring>
#include <algorithm>
#define assert(expr) do {} while (0)
#include "encoder.hh"
#include "decoder.hh"

#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

static const int RX = 12000;

API void *rat_nuevo() { return static_cast<DecoderInterface *>(new Decoder<RX>()); }
API void rat_borra(void *d) { delete static_cast<DecoderInterface *>(d); }

// Mensaje de hasta 170 bytes -> muestras de 16 bits. Devuelve cuántas; -1 si no caben.
API int rat_emite(int fs, const uint8_t *mensaje, int bytes, const int8_t *nombre, int hz, int16_t *salida, int tope) {
	EncoderInterface *e = fs == 48000 ? static_cast<EncoderInterface *>(new Encoder<48000>())
		: static_cast<EncoderInterface *>(new Encoder<12000>());
	uint8_t carga[170] = {0};
	std::memcpy(carga, mensaje, std::min(bytes, 170));
	e->configure(carga, nombre, hz, 0, false);
	const int largo = 1440 * (fs / 1000) / 8;
	int n = 0;
	bool sigue = true;
	while (sigue) {
		if (n + largo > tope) { n = -1; break; }
		sigue = e->produce(salida + n, 0);
		n += largo;
	}
	delete e;
	return n;
}

struct Oido { int32_t estado, modo, errores; float hz; char nombre[12]; uint8_t mensaje[172]; };

// Da al receptor un trozo de rat_trozo() muestras a 12 kHz. Devuelve 1 si ha empezado una ráfaga, 2 si hay mensaje
// completo, 3 si era ilegible, 0 si nada.
API int rat_trozo() { return 1440 * RX / 8000 / 8; }
API int rat_oye(void *p, const int16_t *x, int n, Oido *o) {
	DecoderInterface *d = static_cast<DecoderInterface *>(p);
	if (!d->feed(x, n, 0))
		return 0;
	int s = d->process();
	if (s == STATUS_SYNC || s == STATUS_PING) {
		int32_t modo;
		d->staged(&o->hz, &modo, reinterpret_cast<uint8_t *>(o->nombre));
		o->modo = modo;
		return 1;
	}
	if (s == STATUS_DONE) {
		o->errores = d->fetch(o->mensaje);
		o->mensaje[170] = 0;
		return o->errores >= 0 ? 2 : 3;
	}
	return 0;
}
