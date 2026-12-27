// KTX2 loading, texture arrays put together from one file per layer, and small generated textures.
import * as THREE from 'three/webgpu';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';

export class TextureStore {
	constructor( renderer, base, transcoder ) { this.base = base; this.loader = new KTX2Loader().setTranscoderPath( transcoder ).detectSupport( renderer ); this.bytes = 0; }
	async ktx( file, { srgb = false, wrap = false, aniso = 1 } = {} ) {
		const res = await fetch( this.base + file ); if ( ! res.ok ) throw new Error( `Could not load ${file} (${res.status})` );
		const buf = await res.arrayBuffer(); this.bytes += buf.byteLength;
		const t = await new Promise( ( ok, no ) => this.loader.parse( buf, ok, no ) );
		t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.wrapS = t.wrapT = wrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping; t.anisotropy = aniso; t.flipY = false;
		if ( t.mipmaps.length < 2 ) t.minFilter = THREE.LinearFilter; t.needsUpdate = true; return t;
	}
	async array( files, opts, onEach ) {
		const ts = await Promise.all( files.map( f => this.ktx( f, opts ).then( t => { onEach && onEach(); return t; } ) ) ), a = ts[ 0 ], L = a.mipmaps.length, mips = [];
		for ( let m = 0; m < L; m ++ ) {
			const { width, height, data } = a.mipmaps[ m ], n = data.byteLength, all = new Uint8Array( n * ts.length );
			ts.forEach( ( t, i ) => { const d = t.mipmaps[ m ].data; all.set( new Uint8Array( d.buffer, d.byteOffset, d.byteLength ), i * n ); } ); mips.push( { width, height, data: all } );
		}
		const t = new THREE.CompressedArrayTexture( mips, a.image.width, a.image.height, ts.length, a.format, a.type );
		t.colorSpace = a.colorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = opts.aniso || 8; t.needsUpdate = true; ts.forEach( x => x.dispose() ); return t;
	}
}
function rng( s ) { return () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul( s ^ s >>> 15, 1 | s ); t = t + Math.imul( t ^ t >>> 7, 61 | t ) ^ t; return ( ( t ^ t >>> 14 ) >>> 0 ) / 4294967296; }; }
// tiling noise: r soft blobs, g finer blobs, b vertical streaks, a white noise
export function noiseTexture( size = 512 ) {
	const N = size * size, ch = [ 0, 1, 2 ].map( () => new Float32Array( N ) );
	const layer = ( out, fx, fy, amp, seed ) => { const r = rng( seed ), g = new Float32Array( fx * fy ).map( () => r() * 2 - 1 );
		for ( let y = 0, i = 0; y < size; y ++ ) { const v = y / size * fy, y0 = Math.floor( v ), ty = v - y0, sy = ty * ty * ( 3 - 2 * ty ), a = ( y0 % fy ) * fx, b = ( ( y0 + 1 ) % fy ) * fx;
			for ( let x = 0; x < size; x ++, i ++ ) { const u = x / size * fx, x0 = Math.floor( u ), tx = u - x0, sx = tx * tx * ( 3 - 2 * tx ), p = x0 % fx, q = ( x0 + 1 ) % fx; out[ i ] += amp * ( ( g[ a + p ] * ( 1 - sx ) + g[ a + q ] * sx ) * ( 1 - sy ) + ( g[ b + p ] * ( 1 - sx ) + g[ b + q ] * sx ) * sy ); } } };
	for ( let o = 0; o < 5; o ++ ) { layer( ch[ 0 ], 4 << o, 4 << o, .5 ** o, 11 + o ); layer( ch[ 1 ], 16 << Math.min( o, 4 ), 16 << Math.min( o, 4 ), .62 ** o, 31 + o ); layer( ch[ 2 ], 32 << Math.min( o, 3 ), 2 << Math.min( o, 3 ), .6 ** o, 51 + o ); }
	const d = new Uint16Array( N * 4 ), r = rng( 5 ), H = THREE.DataUtils.toHalfFloat;          // 16 bits: with 8, wide ripples show contour lines
	ch.forEach( ( c, k ) => { let lo = 1e9, hi = - 1e9; for ( const v of c ) { lo = Math.min( lo, v ); hi = Math.max( hi, v ); } for ( let i = 0; i < N; i ++ ) d[ i * 4 + k ] = H( ( c[ i ] - lo ) / ( hi - lo ) ); } );
	for ( let i = 0; i < N; i ++ ) d[ i * 4 + 3 ] = H( r() );
	const t = new THREE.DataTexture( d, size, size, THREE.RGBAFormat, THREE.HalfFloatType ); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t;
}
export function pixel( r, g, b, a = 1 ) { const h = THREE.DataUtils.toHalfFloat, t = new THREE.DataTexture( new Uint16Array( [ h( r ), h( g ), h( b ), h( a ) ] ), 1, 1, THREE.RGBAFormat, THREE.HalfFloatType ); t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true; return t; }
