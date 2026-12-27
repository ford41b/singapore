// Reads the compact files written by tools/py/export_bin.py
const TYPES = { int32: Int32Array, uint32: Uint32Array, uint16: Uint16Array, uint8: Uint8Array };
export async function readPacked( url, onBytes ) {
	const res = await fetch( url );
	if ( ! res.ok ) throw new Error( `Could not load ${url} (${res.status})` );
	const raw = await res.arrayBuffer(); if ( onBytes ) onBytes( raw.byteLength );
	const head = new Uint8Array( raw, 0, 2 );
	// some servers unpack .gz themselves
	const buf = head[ 0 ] === 0x1f && head[ 1 ] === 0x8b ? await new Response( new Blob( [ raw ] ).stream().pipeThrough( new DecompressionStream( 'gzip' ) ) ).arrayBuffer() : raw;
	const n = new Uint32Array( buf, 0, 1 )[ 0 ], header = JSON.parse( new TextDecoder().decode( new Uint8Array( buf, 4, n ) ) ), bytes = new Uint8Array( buf, 4 + n ), arrays = {};
	for ( const k in header.arrays ) {
		const a = header.arrays[ k ], T = TYPES[ a.type ], w = T.BYTES_PER_ELEMENT, N = a.count, m = a.items, out = new T( N * m ); let o = a.offset;
		for ( let c = 0; c < m; c ++ ) {
			let prev = 0;
			if ( w === 4 ) { const p1 = o + N, p2 = p1 + N, p3 = p2 + N; for ( let i = 0, j = c; i < N; i ++, j += m ) { const v = bytes[ o + i ] | bytes[ p1 + i ] << 8 | bytes[ p2 + i ] << 16 | bytes[ p3 + i ] << 24; prev = a.delta ? ( prev + v ) | 0 : v; out[ j ] = prev; } }
			else if ( w === 2 ) { const p1 = o + N; for ( let i = 0, j = c; i < N; i ++, j += m ) { const v = bytes[ o + i ] | bytes[ p1 + i ] << 8; prev = a.delta ? ( prev + v ) & 0xffff : v; out[ j ] = prev; } }
			else for ( let i = 0, j = c; i < N; i ++, j += m ) { prev = a.delta ? ( prev + bytes[ o + i ] ) & 0xff : bytes[ o + i ]; out[ j ] = prev; }
			o += N * w;
		}
		arrays[ k ] = out;
	}
	delete header.arrays;
	return { header, arrays };
}
