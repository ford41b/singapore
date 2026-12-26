// The surface shader. Every solid surface in the city runs through solidMaterial(); windows and leaves have their own.
// Units: light is in cd/m2, lengths in metres. "zu" vectors are z-up as in the world files; the scene itself is y-up.
import * as THREE from 'three/webgpu';
import { Fn, If, Discard, attribute, varying, uniform, uniformArray, texture, vec2, vec3, vec4, float, int, uint, uvec4, mix, step, smoothstep, clamp, max, min, abs, sign, dot, cross, normalize, reflect, exp, exp2, pow, sqrt, fract, floor, sin, cos, select, cameraPosition, positionLocal, positionWorld, normalWorld, modelWorldMatrix, unpackHalf2x16, unpackSnorm4x8, unpackUnorm4x8, unpackUnorm2x16, dFdx, dFdy, screenCoordinate, interleavedGradientNoise, luminance, log2, time, ivec2, Loop, Break, cameraNear, uv as uvNode, frontFacing, mrt, output, velocity, fwidth, hash as sameHash } from 'three/tsl';
import { pixel, noiseTexture } from './textures.js';

export const GLOW = [ 'lamps', 'street', 'signs', 'neon', 'flood', 'windows' ];
export const DETAIL = [ 1e6, 110, 50, 24, 1e6 ];      // metres; 4 = light stand-ins that take over where 3 ends
const S13 = 1 / Math.sqrt( 3 ), S23 = Math.sqrt( 2 / 3 ), S16 = 1 / Math.sqrt( 6 ), S12 = Math.SQRT1_2;
export const toScene = v => vec3( v.x, v.z, v.y.negate() );
export const toWorld = v => vec3( v.x, v.z.negate(), v.y );

export class Shared {
	/** tex: { color, normal: surface arrays, probeA, probeB: reflection probe arrays, probeInfo, probeGrid } */
	constructor( table, rooms, tex ) {
		this.table = table; const a = [], b = [], c = [];
		for ( const s of table ) { a.push( new THREE.Vector4( s.layer, 1 / s.tile, s.bump, s.paint ? 1 : - ( s.bright || 1 ) * ( s.shade ?? 1 ) ) ); b.push( new THREE.Vector4( s.rough[ 0 ], s.rough[ 1 ], s.metal, s.wet ) ); c.push( new THREE.Vector4( s.grime, s.streaks, s.variation, s.ground + 2 * s.atlas + 4 * ( s.glow ? GLOW.indexOf( s.glow ) + 1 : 0 ) + ( s.blades ? 256 : 0 ) ) ); }
		this.mA = uniformArray( a ); this.mB = uniformArray( b ); this.mC = uniformArray( c ); this.rooms = uniformArray( rooms.flatMap( r => [ new THREE.Vector4( ...r.size, r.f0 ), new THREE.Vector4( ...r.wall, r.lit ), new THREE.Vector4( ...r.light, r.strips ), new THREE.Vector4( ...r.glass, r.blind ) ] ) );
		this.glow = uniformArray( GLOW.map( () => 0 ), 'float' );
		const U = { mixAB: 0, wet: 1, puddles: .7, detail: 1, haze: 1 / 5000, exposure: 1, officeLit: .5, wind: .3, mirror: 0, turn: 0, turnA: 0, turnB: 0, ssr: 1, water: 0, time: 0, darkRoom: 1 };
		for ( const k in U ) this[ k ] = uniform( U[ k ] );
		this.hazeTint = uniform( new THREE.Color( 1, 1, 1 ) ); this.prevViewProj = uniform( new THREE.Matrix4() ); this.viewProj = uniform( new THREE.Matrix4() ); this.prevTime = uniform( 0 ); this.prevCam = uniform( new THREE.Vector3() ); this.prevDir = uniform( new THREE.Vector3() );
		this.color = texture( tex.color ); this.normal = texture( tex.normal ); this.noise = texture( noiseTexture() ); this.probeA = texture( tex.probeA ); this.probeB = texture( tex.probeB ); this.probeInfo = texture( tex.probeInfo ); this.probeGrid = texture( tex.probeGrid ); this.gridBox = uniform( new THREE.Vector4( 0, 0, 1, 1 ) );
		this.black = pixel( 0, 0, 0 ); this.neutral = pixel( 1 / 3, 1 / 3, 1 ); this.previous = null; // set by the look pipeline: { color, depth } of the last frame
	}
	// per-chunk textures follow the mesh being drawn, so the whole city shares one compiled shader
	/** 0 to 1 while an area that was just loaded fades in */
	get born() { return this._born ||= uniform( 1 ).onObjectUpdate( ( { object }, self ) => { self.value = object.userData.light?.born ?? 1; } ); }
	chunkTexture( key, fallback ) { return texture( this[ fallback ] ).onObjectUpdate( ( { object }, self ) => { self.value = object.userData.light?.[ key ] || this[ fallback ]; } ); }
	probe( layer, dir, rough ) { return mix( sampleProbe( this.probeA, layer, dir, rough ), sampleProbe( this.probeB, layer, dir, rough ), this.mixAB ); }
	/** light arriving along R (scene space) at P, from the nearest probe with its box taken into account; E: baked light at P, which corrects the probe where it stands in other light */
	reflect( P, R, rough, E ) {
		return Fn( () => {
			// two nearest probes, blended; the blend is exact because a dithered choice shows up as a weave on wet ground
			const g = this.probeGrid.sample( P.xz.sub( this.gridBox.xy ).mul( this.gridBox.zw ) ).level( 0 ).mul( 255 ).toVar(), low = select( P.y.lessThan( 16 ), int( 1 ), int( 0 ) ), k = g.z.div( 255 ).toVar(), here = E && luminance( E ), d = normalize( R ).toVar();
			const one = which => { const id = int( which.add( .5 ) ).mul( low ).toVar(), dir = d.toVar(), info = row => this.probeInfo.load( ivec2( id, row ) ), c = info( 0 ).toVar(), lo = info( 1 ).toVar(), hi = info( 2 ).toVar();
				If( id.greaterThan( int( 0 ) ), () => { const inv = vec3( 1 ).div( select( abs( d ).lessThan( 1e-4 ), vec3( 1e-4 ), d ) ), t = max( lo.xyz.sub( P ).mul( inv ), hi.xyz.sub( P ).mul( inv ) ), far = max( min( min( t.x, t.y ), t.z ), 0 ); dir.assign( P.add( d.mul( far ) ).sub( c.xyz ) ); } );
				const there = max( mix( lo.w, hi.w, this.mixAB ), 1e-4 ); if ( ! here ) return this.probe( id, dir, rough ); return this.probe( id, dir, rough ).mul( clamp( here.div( there ), .12, mix( float( 1.15 ), float( 2 ), rough ) ) ); };
			const out = one( g.x ).toVar(); If( k.greaterThan( .04 ).and( g.x.notEqual( g.y ) ), () => { out.assign( mix( out, one( g.y ), k ) ); } ); return out;
		} )();
	}
}

// ---- reflections -----------------------------------------------------------------------------
// A probe is a square ("octahedral") picture of everything around a point, with blurrier copies beside it.
export const PROBE = { w: 384, h: 256, tiles: [ [ 0, 0, 256 ], [ 256, 0, 128 ], [ 256, 128, 64 ], [ 320, 128, 32 ], [ 320, 160, 16 ], [ 320, 176, 8 ] ] };
const tileU = uniformArray( PROBE.tiles.map( t => new THREE.Vector4( ...t, 0 ) ) );
const octa = Fn( ( [ d ] ) => { const n = d.div( abs( d.x ).add( abs( d.y ) ).add( abs( d.z ) ) ).toVar(); const s = vec2( select( n.x.greaterThanEqual( 0 ), 1, - 1 ), select( n.z.greaterThanEqual( 0 ), 1, - 1 ) ); const w = select( n.y.lessThan( 0 ), vec2( float( 1 ).sub( abs( n.z ) ), float( 1 ).sub( abs( n.x ) ) ).mul( s ), n.xz ); return w.mul( .5 ).add( .5 ); } );
const probeTile = ( tex, layer, uv, level ) => { const t = tileU.element( level ), p = t.xy.add( 2 ).add( uv.mul( t.z.sub( 4 ) ) ); return tex.sample( p.div( vec2( PROBE.w, PROBE.h ) ) ).depth( layer ).level( 0 ).rgb; };
export const sampleProbe = ( tex, layer, dir, rough ) => { const uv = octa( normalize( dir ) ).toVar(), l = clamp( rough.mul( 5 ), 0, 5 ).toVar(), i = floor( l ).min( 4 ); return mix( probeTile( tex, layer, uv, int( i ) ), probeTile( tex, layer, uv, int( i ).add( 1 ) ), l.sub( i ) ); };
const envBRDF = Fn( ( [ f0, rough, nv ] ) => { const r = rough.mul( vec4( - 1, - .0275, - .572, .022 ) ).add( vec4( 1, .0425, 1.04, - .04 ) ).toVar(); const a = min( r.x.mul( r.x ), exp2( nv.mul( - 9.28 ) ) ).mul( r.x ).add( r.y ); const q = vec2( - 1.04, 1.04 ).mul( a ).add( r.zw ); return f0.mul( q.x ).add( q.y ); } );

// ---- vertex data -------------------------------------------------------------------------------
const hash = p => fract( sin( dot( p, vec3( 127.1, 311.7, 74.7 ) ) ).mul( 43758.5453 ) );
export function vertexData( S, { dither = false } = {} ) {
	const d = attribute( 'data', 'uvec4' ), u = attribute( 'uvm', 'vec3' ), f = attribute( 'flag', 'uvec4' ), la = attribute( 'lightA', 'uvec3' ), lb = attribute( 'lightB', 'uvec3' ), flat = v => varying( v ).setInterpolation( THREE.InterpolationSamplingType.FLAT );
	const gs = unpackHalf2x16( d.w ), light = l => vec3( unpackHalf2x16( l.x ), unpackHalf2x16( l.y ).x );
	const v = { nrm: varying( toWorld( modelWorldMatrix.mul( vec4( toScene( unpackSnorm4x8( d.x ).xyz ), 0 ) ).xyz ) ), tint: varying( unpackUnorm4x8( d.y ).xyz ), luv: varying( unpackUnorm2x16( d.z ) ), uv: varying( u.xy ), base: varying( u.z ), grime: varying( gs.x ), streak: varying( gs.y ), mat: flat( f.x ), mapped: flat( f.y ), vl: varying( mix( light( la ), light( lb ), S.mixAB ) ), vd: varying( mix( unpackUnorm4x8( la.z ), unpackUnorm4x8( lb.z ), S.mixAB ).xyz ) };
	// small parts melt away with distance instead of popping
	const wp = modelWorldMatrix.mul( vec4( positionLocal, 1 ) ).xyz, lim = select( f.z.equal( uint( 1 ) ), float( DETAIL[ 1 ] ), select( f.z.equal( uint( 2 ) ), float( DETAIL[ 2 ] ), select( f.z.equal( uint( 3 ) ), float( DETAIL[ 3 ] ), select( f.z.equal( uint( 4 ) ), float( DETAIL[ 3 ] ), float( DETAIL[ 0 ] ) ) ) ) ).mul( S.detail ), dist = wp.distance( cameraPosition ).div( lim );
	if ( dither ) { const far = f.z.equal( uint( 4 ) ), near = smoothstep( 1, .82, dist ); v.fade = varying( select( far, near.sub( 2 ), near ) ); v.position = select( select( far, dist.lessThan( .82 ), dist.greaterThan( 1 ) ), vec3( 0, - 1e4, 0 ), positionLocal ); }
	return v;
}
export const ditherOut = ( S, fade, own = 0 ) => { const n = fract( interleavedGradientNoise( screenCoordinate.xy ).add( S.turn ).add( own ) ); Discard( select( fade.lessThan( - .5 ), n.lessThan( fade.add( 2 ) ), fade.lessThanEqual( n ) ).or( S.born.lessThanEqual( n ) ) ); };

// tangent frame built from the normal alone, the same way the light baker does it
export const frameOf = n => { const flat = abs( n.z ).greaterThan( .92 ), up = select( flat, vec3( 0, 1, 0 ), vec3( 0, 0, 1 ) ), T = normalize( cross( up, n ) ).toVar(), B = cross( n, T ).toVar(); return { T, B }; };
export const lightTextures = S => ( { mapA: S.chunkTexture( 'mapA', 'black' ), dirA: S.chunkTexture( 'dirA', 'neutral' ), mapB: S.chunkTexture( 'mapB', 'black' ), dirB: S.chunkTexture( 'dirB', 'neutral' ) } );
export function bakedLight( S, v, L ) {
	const E = v.vl.toVar(), D = v.vd.toVar();
	If( v.mapped.greaterThan( uint( 0 ) ), () => { E.assign( mix( L.mapA.sample( v.luv ).level( 0 ).rgb, L.mapB.sample( v.luv ).level( 0 ).rgb, S.mixAB ) ); D.assign( mix( L.dirA.sample( v.luv ).level( 0 ).rgb, L.dirB.sample( v.luv ).level( 0 ).rgb, S.mixAB ) ); } );
	return { E, r: vec3( D.xy, float( 1 ).sub( D.x ).sub( D.y ) ), rain: D.z };
}
// relight for a bumped normal n given in the tangent frame
export const relight = ( r, n ) => dot( max( vec3( n.x.mul( S23 ).add( n.z.mul( S13 ) ), n.x.mul( - S16 ).add( n.y.mul( S12 ) ).add( n.z.mul( S13 ) ), n.x.mul( - S16 ).sub( n.y.mul( S12 ) ).add( n.z.mul( S13 ) ) ), 0 ), r ).mul( Math.sqrt( 3 ) );

export function hazeOver( S, color, P ) { const d = P.sub( cameraPosition ), l = d.length(), dir = d.div( max( l, 1e-3 ) ), f = float( 1 ).sub( exp( l.mul( S.haze ).negate() ) ); return mix( color, S.probe( int( 0 ), vec3( dir.x, max( dir.y, .035 ), dir.z ), float( .6 ) ).mul( S.hazeTint ), f ); }
/** last step of every surface: haze, then exposure, so later passes work on screen-like values */
export const finish = ( S, color, P ) => vec4( min( hazeOver( S, color, P ).mul( S.exposure ), 90 ), 1 );

/** what a solid surface is made of at one point, before any light falls on it; rain: 1 = open to the sky. Call inside Fn(). */
export function surface( S, v, P, n, rain ) {
	const A = S.mA.element( v.mat ).toVar(), Bm = S.mB.element( v.mat ).toVar(), C = S.mC.element( v.mat ).toVar(), flags = int( C.w ).toVar(), ground = float( flags.bitAnd( 1 ) ).mul( smoothstep( .45, .75, n.z ) ).toVar(), atlas = float( flags.shiftRight( 1 ).bitAnd( 1 ) ).toVar(), glow = flags.shiftRight( 2 ).bitAnd( 63 ).toVar(), paint = step( 0, A.w ).toVar(), bright = abs( A.w );
	const layer = int( A.x );
	const uv = v.uv.mul( vec2( A.y, A.y.negate() ) ).toVar(), tex = S.color.sample( uv ).depth( layer ).toVar(), nr = S.normal.sample( uv ).depth( layer ).toVar();
	// broad variation, dirt and streaks from one noise texture at several scales
	const wall = v.uv, big = S.noise.sample( wall.mul( .043 ) ).toVar(), mid = S.noise.sample( wall.mul( .31 ) ).toVar(), fine = S.noise.sample( wall.mul( 1.7 ).add( .37 ) ).toVar();
	const tint = pow( v.tint, vec3( 2.2 ) ).toVar(), base = mix( tex.rgb.mul( tint ).mul( bright ), tint.mul( tex.rgb ).mul( 2 ), paint ).toVar(), lum = luminance( base ).toVar();
	const patchy = big.r.mul( .6 ).add( mid.r.mul( .4 ) ).sub( .5 ).toVar(); base.mulAssign( patchy.mul( C.z ).mul( .7 ).add( 1 ) );
	// roads and paving are dug up and closed again: here and there a rectangle of slightly different stone or tar
	const rc = floor( P.xz.div( 4.6 ) ), r1 = hash( vec3( rc, 1.3 ) ), r2 = hash( vec3( rc, 4.1 ) ), rq = abs( P.xz.div( 4.6 ).sub( rc ).sub( vec2( r2.mul( .4 ).add( .3 ), r1.mul( .4 ).add( .3 ) ) ) ).sub( vec2( hash( vec3( rc, 7.7 ) ).mul( .2 ).add( .06 ), hash( vec3( rc, 9.4 ) ).mul( .2 ).add( .06 ) ) ).toVar(), patch = step( max( rq.x, rq.y ), 0 ).mul( step( .84, r1 ) ).mul( ground ).toVar(), seam = smoothstep( .006, .001, abs( max( rq.x, rq.y ) ) ).mul( step( .84, r1 ) ).mul( ground ); base.mulAssign( mix( float( 1 ), mix( float( .7 ), float( 1.22 ), r2 ), patch ) ); base.mulAssign( seam.mul( - .5 ).add( 1 ) );
	// paint fades to chalk and flakes where a wall is worn
	const flake = smoothstep( .60, .72, mid.g.mul( .45 ).add( big.g.mul( .35 ) ).add( fine.r.mul( .2 ) ).add( v.grime.sub( .5 ).mul( .22 ) ) ).mul( paint ).mul( C.x ).mul( float( 1 ).sub( Bm.z ) ).toVar();
	base.assign( mix( base, vec3( lum.mul( .55 ).add( .11 ) ).mul( vec3( 1.04, 1, .93 ) ), flake.mul( .5 ) ) );
	const hag = P.y.sub( v.base ), foot = exp( max( hag, 0 ).div( - .32 ) ).mul( step( - 50, v.base ) ).mul( float( 1 ).sub( ground ) ), dirt = clamp( foot.mul( .85 ).add( v.grime.mul( .55 ) ).mul( mid.g.mul( 1.3 ).add( big.r.mul( .5 ) ) ).mul( C.x ), 0, 1 ).toVar();
	base.mulAssign( mix( vec3( 1 ), vec3( .42, .38, .32 ), dirt.mul( .75 ) ) );
	// within reach of the walker: the unevenness of the trowel and a greyer band where hands and bags rub along
	const dent = vec2( 0 ).toVar(), arm = smoothstep( 16, 5, cameraPosition.sub( P ).length() ).mul( float( 1 ).sub( ground ) ).mul( paint ).mul( float( 1 ).sub( Bm.z ) ).mul( select( glow.greaterThan( int( 0 ) ), float( 0 ), float( 1 ) ) ).toVar();
	If( arm.greaterThan( .01 ), () => {
		const touch = exp( hag.sub( 1.12 ).mul( hag.sub( 1.12 ) ).mul( - 5 ) ).mul( step( - 50, v.base ) ).mul( mid.g.mul( .8 ).add( fine.r.mul( .4 ) ) ).mul( C.x ).mul( arm ); base.mulAssign( mix( vec3( 1 ), vec3( .62, .58, .52 ), touch.mul( .5 ) ) );
		dent.assign( S.noise.sample( wall.mul( 2.9 ).add( .11 ) ).rg.sub( .5 ).mul( .10 ).add( S.noise.sample( wall.mul( .83 ).add( .71 ) ).rg.sub( .5 ).mul( .09 ) ).mul( arm ) );
	} );
	const run = S.noise.sample( wall.mul( vec2( .33, .035 ) ) ).b, run2 = S.noise.sample( wall.mul( vec2( 1.1, .07 ) ).add( .21 ) ).b, streak = clamp( smoothstep( .5, .85, run.mul( .7 ).add( run2.mul( .3 ) ) ).mul( smoothstep( .35, .7, big.b.mul( .6 ).add( mid.r.mul( .4 ) ) ) ).mul( v.streak ).mul( C.y ), 0, 1 ).toVar(); base.mulAssign( mix( vec3( 1 ), vec3( .45, .43, .40 ), streak.mul( select( glow.greaterThan( int( 0 ) ), float( 0 ), float( .5 ) ) ) ) );
	// water: damp stone is darker, puddles sit in low spots and joints
	const open = clamp( rain, 0, 1 ).mul( S.wet ).toVar(), height = tex.a, low = big.g.mul( .55 ).add( S.noise.sample( P.xz.mul( .11 ) ).r.mul( .45 ) ).toVar();
	// grass swallows water: no puddles, little gloss, and it stays green in blue light
	const turf = float( 1 ).sub( step( 256, C.w ) ).toVar(); base.mulAssign( mix( vec3( .82, 1.18, .55 ), vec3( 1 ), turf ) );
	const wetUp = mix( smoothstep( - .2, .8, n.z ).mul( .75 ).add( .25 ), 1, ground ), damp = open.mul( wetUp ).mul( Bm.w ).toVar(), pool = smoothstep( .47, .6, low.add( float( .5 ).sub( height ).mul( .16 ) ).add( S.puddles.sub( .7 ).mul( .3 ) ) ).mul( open ).mul( ground ).mul( turf ).toVar(), film = clamp( damp.mul( smoothstep( .75, .25, height ).mul( .5 ).add( .5 ) ), 0, 1 ).mul( ground ).toVar();
	// what years of feet and food stalls leave on paving: spills, trodden chewing gum, pale tide marks where puddles dried
	If( ground.mul( turf ).greaterThan( .5 ), () => {
		const g1 = S.noise.sample( P.xz.mul( .19 ).add( .61 ) ).toVar(), spill = smoothstep( .5, .66, g1.g.mul( .55 ).add( fine.g.mul( .15 ) ).add( mid.b.mul( .3 ) ) ), tide = smoothstep( .022, .004, abs( low.add( fine.b.sub( .5 ).mul( .03 ) ).sub( .53 ) ) ).mul( float( 1 ).sub( open ) );
		const gp = P.xz.div( .46 ).toVar(), gc = floor( gp ).toVar(), gh = hash( vec3( gc, 5.5 ) ).toVar(), gd = gp.sub( gc ).sub( vec2( hash( vec3( gc, 2.7 ) ), hash( vec3( gc, 8.9 ) ) ).mul( .7 ).add( .15 ) ).length().mul( .46 ), gr = gh.mul( .016 ).add( .007 ), gum = smoothstep( gr, gr.mul( .75 ), gd ).mul( step( .62, gh ) ).mul( smoothstep( 13, 5, cameraPosition.sub( P ).length() ) );
		base.mulAssign( mix( vec3( 1 ), vec3( .66, .63, .6 ), spill.mul( C.x ) ) ); base.mulAssign( tide.mul( .16 ).add( .84 ) ); base.assign( mix( base, vec3( .035, .034, .033 ), gum.mul( .62 ) ) );
	} );
	base.mulAssign( mix( float( 1 ), mix( float( .55 ), float( .36 ), ground ), damp ) );
	const rough = mix( Bm.x, Bm.y, nr.z ).add( dirt.mul( .12 ) ).toVar(); rough.assign( mix( rough, nr.z, atlas.mul( select( glow.greaterThan( int( 0 ) ), float( 0 ), float( 1 ) ) ) ) ); rough.assign( mix( rough, rough.mul( .42 ), damp.mul( .85 ) ) ); rough.assign( mix( rough, .13, film.mul( .8 ) ) ); rough.assign( mix( rough, .025, pool ) );
	const nt = vec3( nr.xy.mul( 2 ).sub( 1 ).mul( A.z ).add( dent ), 1 ).toVar(); nt.xy.mulAssign( mix( float( 1 ), float( .3 ), film ).mul( float( 1 ).sub( pool.mul( .985 ) ) ) ); nt.assign( normalize( nt ) );
	return { tex, nr, tint, base, rough, nt, pool, turf, open, glow, atlas, ground, metal: Bm.z };
}

export function solidMaterial( S, { detail = false, ssr = null } = {} ) {
	const m = new THREE.MeshBasicNodeMaterial( { name: detail ? 'city detail' : 'city solid' } ), v = vertexData( S, { dither: detail } ), L = lightTextures( S ); if ( detail ) m.positionNode = v.position; m.fog = false; m.toneMapped = false;
	m.colorNode = Fn( () => {
		if ( detail ) ditherOut( S, v.fade );
		const P = positionWorld, V = normalize( cameraPosition.sub( P ) ).toVar(), n = normalize( v.nrm ).toVar(), { T, B } = frameOf( n ), light = bakedLight( S, v, L );
		const { tex, nr, tint, base, rough, nt, pool, turf, open, glow, atlas, ground, metal } = surface( S, v, P, n, light.rain );
		const N = normalize( T.mul( nt.x ).add( B.mul( nt.y ) ).add( n.mul( nt.z ) ) ).toVar(), Ns = toScene( N ).toVar(), nv = clamp( dot( Ns, V ), .02, 1 ).toVar(), ao = mix( nr.w, 1, pool );
		const diffuse = base.mul( float( 1 ).sub( metal ) ).mul( light.E ).mul( relight( light.r, nt ) ).mul( ao );
		const f0 = mix( vec3( mix( float( .04 ), float( .022 ), pool ) ), base, metal ), R = reflect( V.negate(), Ns ).toVar(), Rl = vec3( R.x, abs( R.y ).mul( step( 0, n.z ) ).add( R.y.mul( float( 1 ).sub( step( 0, n.z ) ) ) ), R.z );
		const spec = S.reflect( P, Rl, rough, light.E ).toVar(); if ( S.trace ) S.trace( { P, R: Rl, N: Ns, V, rough, ground, spec, wet: open } );
		const F = envBRDF( f0, rough, nv ).mul( turf.mul( .75 ).add( .25 ) ), out = ( S.show === 'light' ? light.E.mul( .3 ) : S.show === 'reflections' ? spec.mul( F ).mul( ao ).mul( 2 ) : S.show === 'colour' ? base.mul( 60 ) : diffuse.add( spec.mul( F ).mul( ao ) ) ).toVar();
		// light sources
		If( glow.greaterThan( int( 0 ) ), () => { const cell = floor( vec3( P.x, P.z, P.y ).div( vec3( 4, 4, 2.5 ) ) ), seed = dot( cell, vec3( 73, 179, 283 ) ).add( 400003 ), tube = sameHash( seed ), tick = sameHash( seed.add( floor( S.time.mul( 11 ) ).mod( 9973 ).mul( 7 ) ) ), flicker = select( glow.equal( int( GLOW.indexOf( 'neon' ) + 1 ) ).and( tube.greaterThan( .7 ) ).or( glow.equal( int( GLOW.indexOf( 'signs' ) + 1 ) ).and( tube.greaterThan( .97 ) ) ), mix( float( 1 ), mix( float( .35 ), float( 1 ), step( .3, tick ) ), step( .72, fract( S.time.mul( .13 ).add( tube.mul( 9 ) ) ) ) ), float( 1 ) ), g = S.glow.element( glow.sub( 1 ) ).mul( v.streak ).mul( flicker ); const face = tex.rgb.mul( smoothstep( .1, .62, dot( tex.rgb, vec3( .2126, .7152, .0722 ) ) ).mul( .4 ).add( .03 ) ); /* on a light box dark paint blocks the light and pale letters shine */ out.assign( mix( tint, face, atlas ).mul( g ).add( out.mul( mix( float( .6 ), float( 1 ), atlas ) ) ) ); } );
		return finish( S, out, P );
	} )();
	return m;
}

// ---- windows: a glass pane with a furnished room drawn behind it ---------------------------------
/** the furnished room drawn behind a pane, seen along V. Call inside Fn(). */
export function room( S, v, P, V, n, { T, B }, daylight ) {
	const Vw = toWorld( V ).toVar();
	const kind = int( v.tint.y.mul( 255 ).add( .5 ) ).mul( 4 ).toVar(), r0 = S.rooms.element( kind ).toVar(), r1 = S.rooms.element( kind.add( 1 ) ).toVar(), r2 = S.rooms.element( kind.add( 2 ) ).toVar(), r3 = S.rooms.element( kind.add( 3 ) ).toVar(), seed = floor( v.tint.z.mul( 255 ).add( .5 ) ).div( 255 ).toVar();      // rounded: the last digits differ from pixel to pixel, and so would the dice
	// which room, and where the sight line leaves it
	const uv = v.uv.toVar(), px = max( fwidth( v.uv.x ), fwidth( v.uv.y ) ).toVar(), finer = w => smoothstep( w * .5, w * .16, px );      // px: metres to a pixel. finer(w): 1 while a pattern w metres wide can still be seen, then 0, so that far windows do not sparkle
	const cell = floor( vec2( uv.x.div( r0.x ).add( seed ), uv.y.div( r0.y ) ) ).toVar(), h1 = hash( vec3( cell, seed ) ).toVar(), h2 = hash( vec3( cell.yx, seed.add( .37 ) ) ).toVar(), h3 = hash( vec3( cell.add( 7.7 ), seed.add( .71 ) ) ).toVar();
	const p = vec3( fract( uv.x.div( r0.x ).add( seed ) ).mul( r0.x ), fract( uv.y.div( r0.y ) ).mul( r0.y ), 0 ).toVar(), d = vec3( dot( Vw, T ).negate(), dot( Vw, B ).negate(), max( dot( Vw, n ), .02 ) ).toVar();
	const inv = vec3( 1 ).div( select( abs( d ).lessThan( 1e-4 ), vec3( 1e-4 ), d ) ), t3 = max( p.negate().mul( inv ), vec3( r0.xyz ).sub( p ).mul( inv ) ).toVar(), t = min( min( t3.x, t3.y ), t3.z ).toVar(), q = p.add( d.mul( t ) ).toVar();
	const strips = step( .5, r2.w ).mul( step( r2.w, 1.5 ) ).toVar(), hall = step( 1.5, r2.w ).mul( step( r2.w, 2.5 ) ).toVar(), shop = step( 2.5, r2.w ).toVar();
	// offices switch on and off by tenant: a run of rooms on one floor, sometimes a whole floor, with a few exceptions
	const zone = hash( vec3( floor( cell.x.div( 5 ).add( hash( vec3( cell.y, seed, 3.1 ) ) ) ), cell.y, seed ) ).toVar(), storey = hash( vec3( cell.y, seed.add( .13 ), 1.7 ) ).toVar(), pick = mix( h1, mix( zone, storey, step( .62, hash( vec3( seed, cell.y, 9.2 ) ) ) ), strips.mul( .74 ) ).toVar();
	const lit = select( v.tint.x.greaterThan( .9 ), float( 1 ), select( v.tint.x.greaterThan( .1 ), step( pick, r1.w.mul( S.officeLit ) ), float( 0 ) ) ).toVar();
	const back = step( t3.z, t ).toVar(), side = step( t3.x, t ).toVar(), ceil = float( 1 ).sub( back ).mul( float( 1 ).sub( side ) ).mul( step( 0, d.y ) ), flr = float( 1 ).sub( back ).mul( float( 1 ).sub( side ) ).mul( step( d.y, 0 ) );
	const wall = r1.rgb.mul( mix( vec3( .8, .85, .9 ), vec3( 1.1, 1, .88 ), h2 ) ).toVar(); wall.assign( mix( wall, vec3( .62 ), ceil ) ); wall.assign( mix( wall, wall.mul( vec3( .42, .34, .28 ) ), flr ) );
	// things against the back wall: shelves, cabinets, pictures
	const bw = vec2( q.x, q.y ).toVar(), bc = floor( bw.div( vec2( .9, .62 ) ).add( h3.mul( 5 ) ) ), bh = hash( vec3( bc, h2 ) ); wall.mulAssign( mix( float( 1 ), mix( float( .35 ), float( 1.15 ), bh ), back.mul( step( .45, bh ) ).mul( step( bw.y, r0.y.mul( .75 ) ) ) ) );
	// fall-off from the lamp or light strips on the ceiling
	const L = vec3( r0.x.mul( .5 ), r0.y.mul( .93 ), r0.z.mul( .45 ) ).sub( q ), fall = float( 1 ).div( float( .55 ).add( dot( L, L ).mul( .16 ) ) ).toVar(), sx = abs( fract( q.x.div( 1.6 ) ).sub( .5 ) ).lessThan( .07 ), sz = fract( q.z.div( 1.5 ) ).lessThan( .8 ), panel = ceil.mul( select( sx.and( sz ), float( 1 ), float( 0 ) ) ).mul( strips );
	const tone = mix( h2, zone, .8 ), warm = mix( r2.rgb, r2.rgb.mul( mix( vec3( 1.12, .9, .62 ), vec3( .86, 1, 1.22 ), smoothstep( .25, .75, tone ) ) ), strips ).toVar(), room = wall.mul( warm ).mul( fall ).mul( mix( mix( float( .28 ), float( .22 ), strips ), float( 1.5 ), mix( h3.mul( h3 ), zone.mul( h3.mul( .4 ).add( .8 ) ), strips ) ) ).add( warm.mul( panel ).mul( mix( float( 4 ), float( 11 ), h3 ) ) ).toVar();
	// lobbies: a finished back wall with lifts, washed by downlights; round columns in the room; a reception desk; a floor polished enough to mirror the wall
	If( hall.greaterThan( .5 ), () => {
		const X = select( side.greaterThan( .5 ), q.z, q.x ).toVar(), Y = select( flr.greaterThan( .5 ), min( abs( p.y.add( d.y.mul( t3.z ) ) ), r0.y ), q.y ).toVar(), dy = max( r0.y.mul( .97 ).sub( Y ), 0 ).toVar(), sc = fract( X.div( 2.4 ) ).sub( .5 ).mul( 2.4 ), wash = exp( sc.mul( sc ).negate().div( dy.mul( dy ).mul( .2 ).add( .1 ) ) ).mul( exp( dy.mul( - .42 ) ) ).mul( 1.15 ).add( exp( dy.mul( - .16 ) ).mul( .3 ) );
		const finishWall = mix( select( h2.lessThan( .36 ), r1.rgb, select( h2.lessThan( .7 ), vec3( .24, .13, .07 ).mul( mix( float( .82 ), abs( fract( X.div( .16 ) ).sub( .5 ) ).mul( 1.1 ).add( .55 ), finer( .16 ) ) ), vec3( .10, .115, .105 ) ) ), r1.rgb.mul( .8 ), side ), slab = hash( vec3( floor( X.div( 1.2 ) ), floor( Y.div( 2.4 ) ), seed ) ).mul( .34 ).add( .8 ), joint = mix( float( 1 ), step( .012, fract( X.div( 1.2 ) ) ).mul( step( .008, fract( Y.div( 2.4 ) ) ) ).mul( .5 ).add( .5 ), finer( .12 ) );
		const bay = floor( X.div( 4.5 ) ), what = hash( vec3( bay, h2, seed ) ), off = abs( fract( X.div( 4.5 ) ).sub( .5 ) ).mul( 4.5 ), door = step( off, 1.05 ).mul( step( Y, 2.45 ) ).mul( step( .38, what ) ).mul( float( 1 ).sub( side ) ), leaf = step( .02, off ).mul( step( off, .98 ) ).mul( .8 ).add( .2 );
		const plain = finishWall.mul( slab ).mul( joint ).mul( wash ), face = mix( plain, select( what.greaterThan( .8 ), vec3( .012 ), vec3( .2, .185, .16 ).mul( leaf ).mul( wash.mul( .5 ).add( .16 ) ) ), door ).toVar();
		const rl = max( px, .07 ), dots = vec2( fract( q.x.div( 1.8 ) ).sub( .5 ), fract( q.z.div( 1.8 ) ).sub( .5 ) ).mul( 1.8 ).length(), R = select( ceil.greaterThan( .5 ), vec3( .13 ).add( smoothstep( rl.mul( 1.3 ), rl.mul( .7 ), dots ).mul( float( .07 ).div( rl ).pow( 2 ).mul( 12 ) ) ), select( flr.greaterThan( .5 ), vec3( .085, .076, .066 ).mul( fall.add( .3 ) ).add( face.mul( .34 ) ), face ) ).toVar();
		const tk = r0.z.mul( .7 ).div( d.z ), k = p.add( d.mul( tk ) ), desk = step( tk, t ).mul( step( abs( k.x.sub( r0.x.mul( h1.mul( .4 ).add( .3 ) ) ) ), 2.1 ) ).mul( step( k.y, 1.1 ) ).mul( step( 0, k.y ) ); R.assign( mix( R, mix( vec3( .11, .075, .045 ), vec3( 1.1 ), step( 1.02, k.y ) ).mul( .5 ), desk ) );
		const tc = r0.z.mul( .3 ).div( d.z ), c = p.add( d.mul( tc ) ), cx = fract( c.x.div( 6 ) ).sub( .5 ).mul( 6 ).div( .42 ).toVar(), column = step( tc, t ).mul( step( abs( cx ), 1 ) ).mul( step( 0, c.y ) ).mul( step( c.y, r0.y ) ); R.assign( mix( R, r1.rgb.mul( sqrt( max( float( 1 ).sub( cx.mul( cx ) ), 0 ) ).mul( .5 ).add( .12 ) ).mul( exp( c.y.sub( r0.y ).mul( .22 ) ).mul( .55 ).add( .2 ) ), column ) );
		room.assign( warm.mul( R ).mul( h3.mul( .6 ).add( .5 ) ) ); wall.assign( min( R, vec3( .8 ) ) );
	} );
	// shops: lit shelves full of goods along the walls, a table of them in the middle under a pendant lamp, spots in a pale ceiling
	If( shop.greaterThan( .5 ), () => {
		const c1 = cos( h2.add( vec3( 0, .33, .67 ) ).mul( Math.PI * 2 ) ).mul( .07 ).add( vec3( .2, .185, .17 ) ).toVar(), c2 = vec3( .5, .45, .37 ), c3 = vec3( .03, .028, .028 ), wood = mix( vec3( .13, .075, .04 ), vec3( .33, .27, .2 ), step( .5, h1 ) ).toVar(), fin = finer( .12 ).toVar();
		// what stands at x, y metres above a board: colour, and 1 where something is
		const goods = ( x, y, id, wide, tall ) => { const c = floor( x.div( wide ) ), a = hash( vec3( c, id, h2 ) ), b = hash( vec3( id, c, h1.add( .3 ) ) ), f = fract( x.div( wide ) ).sub( .5 ), col = select( b.lessThan( .45 ), c1, select( b.lessThan( .82 ), c2, c3 ) ).mul( a.mul( .6 ).add( .6 ) ).mul( float( 1.15 ).sub( f.mul( f ).mul( 2.6 ) ) ), on = step( y, a.mul( .65 ).add( .35 ).mul( tall ) ).mul( step( 0, y ) ).mul( step( abs( f ), b.mul( .14 ).add( .33 ) ) ).mul( step( .1, b ) ); return vec4( mix( c1.add( c2 ).mul( .42 ), col, fin ), mix( float( .5 ).mul( step( y, float( tall * .7 ) ) ).mul( step( 0, y ) ), on, fin ) ); };
		// a polished floor shows the wall behind it upside down
		const away = min( t3.x, t3.z ).toVar(), w0 = p.add( d.mul( select( flr.greaterThan( .5 ), away, t ) ) ).toVar(), X = select( select( flr.greaterThan( .5 ), t3.x.lessThan( t3.z ), side.greaterThan( .5 ) ), w0.z.add( 3.3 ), w0.x ).toVar(), Y = abs( w0.y ).toVar(), row = floor( Y.sub( .36 ).div( .46 ) ).toVar(), ly = Y.sub( .36 ).sub( row.mul( .46 ) ).toVar(), bay = floor( X.div( 1.15 ) ).toVar(), what = hash( vec3( bay, h3, seed ) ).toVar(), glow = exp( ly.sub( .46 ).mul( 7 ) ).mul( .95 ).add( .22 ), spot = exp( abs( fract( X.div( 1.15 ) ).sub( .5 ) ).mul( - 3.2 ).mul( float( 1.4 ).sub( Y.div( r0.y ) ) ) ).mul( .8 ).add( .25 );
		const plain = mix( r1.rgb.mul( .75 ), c1.mul( .9 ), step( .6, h3 ) ).mul( exp( Y.sub( r0.y ).mul( .5 ) ).mul( .75 ).add( .2 ) ).mul( spot ).toVar(), g = goods( X, ly.sub( .035 ), row.add( bay.mul( 7 ) ), .19, .3 ).toVar(), upright = step( .47, abs( fract( X.div( 1.15 ) ).sub( .5 ) ) );
		const shelf = mix( mix( plain.mul( glow ), g.rgb.mul( glow.mul( .5 ).add( .6 ) ), g.w ), wood.mul( .8 ), max( step( ly, .035 ).mul( finer( .07 ).mul( .7 ).add( .3 ) ), upright ) ), print = step( abs( fract( X.div( 1.15 ) ).sub( .5 ) ), .36 ).mul( step( abs( Y.sub( 1.55 ) ), .62 ) );
		const poster = mix( plain, mix( c1.mul( 1.5 ), c2, smoothstep( .1, - .1, Y.sub( 1.4 ).add( sin( X.mul( 4 ).add( h1.mul( 9 ) ) ).mul( .2 ) ) ) ), print ), face = select( Y.greaterThan( 2.66 ), plain, select( what.greaterThan( .74 ), poster, select( Y.lessThan( .36 ), wood.mul( .45 ), shelf ) ) ).toVar();
		const rl = max( px, .05 ), dots = vec2( fract( q.x.div( 1.5 ) ).sub( .5 ), fract( q.z.div( 1.25 ) ).sub( .5 ) ).mul( vec2( 1.5, 1.25 ) ).length(), R = select( ceil.greaterThan( .5 ), vec3( .17 ).add( smoothstep( rl.mul( 1.3 ), rl.mul( .7 ), dots ).mul( float( .05 ).div( rl ).pow( 2 ).mul( 11 ) ) ), select( flr.greaterThan( .5 ), wood.mul( .5 ).mul( fall.mul( .7 ).add( .2 ) ).add( face.mul( .16 ) ), face ) ).toVar();
		// corners get less light
		const cn = min( min( q.x, r0.x.sub( q.x ) ).add( side.mul( 9 ) ), min( min( q.y, r0.y.sub( q.y ) ).add( ceil.add( flr ).mul( 9 ) ), r0.z.sub( q.z ).add( back.mul( 9 ) ) ) ); R.mulAssign( float( 1 ).sub( exp( cn.max( 0 ).mul( - 2.6 ) ).mul( .55 ) ) );
		// the table: its front, its top as seen from above, and what lies on it
		const zt = r0.z.mul( .36 ).toVar(), mx = r0.x.mul( h1.mul( .3 ).add( .35 ) ).toVar(), tf = zt.div( d.z ), kf = p.add( d.mul( tf ) ), tt = p.y.sub( .82 ).div( max( d.y.negate(), 1e-3 ) ), kt = p.add( d.mul( tt ) ), tg = zt.add( .35 ).div( d.z ), kg = p.add( d.mul( tg ) ).toVar();
		R.assign( mix( R, wood.mul( 1.9 ), step( tt, t ).mul( step( abs( kt.x.sub( mx ) ), .8 ) ).mul( step( abs( kt.z.sub( zt ).sub( .35 ) ), .35 ) ).mul( step( d.y, 0 ) ) ) );
		R.assign( mix( R, wood.mul( mix( float( .28 ), float( .8 ), step( .77, kf.y ) ) ), step( tf, t ).mul( step( abs( kf.x.sub( mx ) ), .8 ) ).mul( step( kf.y, .82 ) ).mul( step( 0, kf.y ) ) ) );
		const o = goods( kg.x.sub( mx ).add( 9 ), kg.y.sub( .82 ), h3.mul( 40 ).add( 3 ), .27, .34 ).toVar(), near = step( tg, t ).toVar(); R.assign( mix( R, o.rgb.mul( 1.1 ), o.w.mul( near ).mul( step( abs( kg.x.sub( mx ) ), .68 ) ) ) );
		const lx = kg.x.sub( mx ).toVar(), lamp = near.mul( smoothstep( .015, 0, abs( kg.y.sub( 2.18 ) ).sub( .11 ) ) ).mul( smoothstep( .015, 0, abs( lx ).sub( float( .17 ).sub( kg.y.sub( 2.18 ).mul( .7 ) ) ) ) ), cord = near.mul( step( abs( lx ), .008 ) ).mul( step( 2.28, kg.y ) ).mul( finer( .03 ) ); R.assign( mix( R, vec3( .03 ), cord ) ); R.assign( mix( R, vec3( 3.2 ), lamp ) );
		room.assign( warm.mul( R ).mul( h3.mul( .35 ).add( .75 ) ) ); wall.assign( min( R, vec3( .8 ) ) );
	} );
	// furniture at mid depth, seen as soft dark shapes
	const tm = r0.z.mul( .42 ).div( d.z ), qm = p.add( d.mul( tm ) ), fh = hash( vec3( floor( qm.x.div( .55 ) ), h1, h3 ) ), inFront = step( tm, t ).mul( float( 1 ).sub( max( hall, shop ) ) ); room.mulAssign( mix( float( 1 ), float( .22 ), inFront.mul( smoothstep( .03, 0, qm.y.sub( fh.mul( .55 ).add( .42 ) ) ) ) ) );
	// a table lamp in most lived-in rooms, and its glow on the wall behind
	const homely = float( 1 ).sub( strips ).mul( float( 1 ).sub( max( hall, shop ) ) ).toVar(), tl = r0.z.mul( .62 ).div( d.z ), ql = p.add( d.mul( tl ) ).sub( vec3( r0.x.mul( h1.mul( .5 ).add( .25 ) ), 1.28, 0 ) ), shadeUp = smoothstep( .02, 0, abs( ql.y ).sub( .15 ) ).mul( smoothstep( .02, 0, abs( ql.x ).sub( float( .19 ).sub( ql.y.mul( .22 ) ) ) ) ), halo = exp( dot( q.sub( vec3( r0.x.mul( h1.mul( .5 ).add( .25 ) ), 1.5, r0.z.mul( .66 ) ) ), q.sub( vec3( r0.x.mul( h1.mul( .5 ).add( .25 ) ), 1.5, r0.z.mul( .66 ) ) ) ).mul( - .55 ) );
	room.mulAssign( mix( float( 1 ), halo.mul( 2.2 ).add( .55 ), homely ) ); room.addAssign( warm.mul( shadeUp ).mul( step( tl, t ) ).mul( homely ).mul( 3.4 ) );
	const dim = wall.mul( daylight ).mul( exp( q.z.mul( mix( float( - .55 ), float( - .16 ), hall ) ) ) ).mul( mix( float( .3 ), float( .55 ), hall ) );
	const inside = dim.add( room.mul( S.glow.element( 5 ) ).mul( lit ) ).toVar();          // daylight reaches a room whether its lamps are on or not
	// blinds or curtains in some rooms
	const drop = r0.y.mul( mix( float( .15 ), float( 1 ), h3 ) ), hasBlind = step( h2, r3.w ).mul( step( r0.y.sub( drop ), p.y.add( d.y.mul( .06 ) ) ) ), slat = mix( float( .875 ), fract( p.y.mul( 28 ) ).mul( .35 ).add( .7 ), finer( .07 ) ); inside.assign( mix( inside, mix( daylight.mul( .45 ), warm.mul( S.glow.element( 5 ) ).mul( .55 ), lit ).mul( slat ), hasBlind.mul( .93 ) ) );
	// hotel rooms: a sheer curtain across some windows, heavy drapes gathered at both sides
	const dressed = step( r2.w, - .5 ).toVar(), fx = p.x.add( d.x.mul( .1 ) ), dx = abs( fx.sub( r0.x.mul( .5 ) ) ), fold = sin( fx.mul( 46 ).add( sin( fx.mul( 17 ).add( h1.mul( 9 ) ) ).mul( 1.6 ) ) ).mul( .5 ).mul( finer( .2 ) ).add( .5 ).toVar(), sheer = step( h1, .55 ).mul( dressed ), drape = smoothstep( 0, .02, dx.sub( h3.mul( .45 ).add( .42 ) ) ).mul( dressed ), behind = mix( daylight.mul( 1.2 ), warm.mul( S.glow.element( 5 ) ).mul( h3.mul( h3 ).mul( 1.2 ).add( .3 ) ), lit ).toVar();
	inside.assign( mix( inside, inside.mul( .35 ).add( behind.mul( fold.mul( .16 ).add( .3 ) ) ), sheer ) ); inside.assign( mix( inside, behind.mul( vec3( .8, .62, .42 ) ).mul( fold.mul( fold ).mul( .3 ).add( .07 ) ), drape ) );
	// the pane itself: slightly out of true, a little dirty
	const pane = floor( uv.div( vec2( r0.x.min( 1.6 ), 1.8 ) ) ), tilt = vec2( hash( vec3( pane, seed ) ), hash( vec3( pane.yx, seed.add( .5 ) ) ) ).sub( .5 ).mul( .012 ), wob = S.noise.sample( uv.mul( .07 ).add( seed ) ).rg.sub( .5 ).mul( .016 );
	const Ns = toScene( normalize( n.add( T.mul( tilt.x.add( wob.x ) ) ).add( B.mul( tilt.y.add( wob.y ) ) ) ) ).toVar(), nv = clamp( dot( Ns, V ), .02, 1 ), f = r0.w.add( float( 1 ).sub( r0.w ).mul( pow( float( 1 ).sub( nv ), 5 ) ) ).toVar();
	return { inside: inside.mul( r3.rgb ), Ns, f, f0: r0.w, seed, uv };
}

export function windowMaterial( S, { arriving = false } = {} ) {
	const m = new THREE.MeshBasicNodeMaterial( { name: 'city windows' } ), v = vertexData( S ); m.fog = false; m.toneMapped = false;
	m.colorNode = Fn( () => {
		if ( arriving ) ditherOut( S, float( 1 ) );
		const P = positionWorld, V = normalize( cameraPosition.sub( P ) ).toVar(), n = normalize( v.nrm ).toVar(), daylight = light0( S, v ).toVar(), { inside, Ns, f, seed, uv } = room( S, v, P, V, n, frameOf( n ), daylight );
		const spec = S.reflect( P, reflect( V.negate(), Ns ), float( .03 ), daylight.mul( 1.6 ) ), dust = clamp( v.grime.add( v.streak.mul( .3 ) ).mul( S.noise.sample( uv.mul( .23 ).add( seed ) ).g.mul( .8 ).add( .1 ) ), 0, 1 ).mul( .08 ).toVar();
		return finish( S, inside.mul( float( 1 ).sub( f ) ).mul( float( 1 ).sub( dust ) ).add( spec.mul( f ) ).add( daylight.mul( dust ).mul( .5 ) ), P );
	} )();
	return m;
}
const light0 = ( S, v ) => { const L = S._lt || ( S._lt = lightTextures( S ) ); return bakedLight( S, v, L ).E; };

// ---- things of your own ---------------------------------------------------------------------------
/** a material for objects that are not part of the city: lit and mirrored by the nearest reflection points, in every lighting state */
export function ownMaterial( S, { color = 0xffffff, map = null, roughness = .6, metalness = 0 } = {} ) {
	const m = new THREE.MeshBasicNodeMaterial( { name: 'lit by the city' } ), paint = uniform( new THREE.Color( color ) ), rough = uniform( roughness ), metal = uniform( metalness ); m.fog = false; m.toneMapped = false;
	m.colorNode = Fn( () => {
		const P = positionWorld, N = normalize( normalWorld ).toVar(), V = normalize( cameraPosition.sub( P ) ).toVar(), base = ( map ? texture( map ).rgb.mul( paint ) : paint.mul( 1 ) ).toVar(), f0 = mix( vec3( .04 ), base, metal );
		const light = S.reflect( P, N, float( 1 ) ), mirror = S.reflect( P, reflect( V.negate(), N ), rough ); return finish( S, base.mul( float( 1 ).sub( metal ) ).mul( light ).add( mirror.mul( envBRDF( f0, rough, clamp( dot( N, V ), 0, 1 ) ) ) ), P );
	} )();
	return m;
}

// ---- leaves ---------------------------------------------------------------------------------------
export function leafMaterial( S ) {
	const m = new THREE.MeshBasicNodeMaterial( { name: 'city leaves', side: THREE.DoubleSide } ), v = vertexData( S, { dither: true } ), wp = modelWorldMatrix.mul( vec4( positionLocal, 1 ) ).xyz; m.fog = false; m.toneMapped = false;
	const swing = t => sin( t.mul( 1.1 ).add( wp.x.mul( .35 ) ).add( wp.z.mul( .27 ) ) ).mul( .035 ).add( sin( t.mul( 3.7 ).add( wp.x.mul( 1.9 ) ).add( wp.y.mul( 2.3 ) ) ).mul( .012 ) ).mul( S.wind ).mul( v.streak ); const push = s => vec3( s, s.mul( .4 ), s.mul( .7 ) ), now = push( swing( S.time ) ), before = push( swing( S.prevTime ) ); m.positionNode = v.position.add( now );
	// tell the upscaler how far the wind moved each leaf, so leaves stay crisp
	const c1 = varying( S.viewProj.mul( vec4( wp.add( now ), 1 ) ) ), c0 = varying( S.prevViewProj.mul( vec4( wp.add( before ), 1 ) ) ); m.mrtNode = mrt( { velocity: vec4( c1.xy.div( c1.w ).sub( c0.xy.div( c0.w ) ), c1.w, 1 ) } );
	m.colorNode = Fn( () => {
		// far off, a spray is lace: let through what it lets through
		const A = S.mA.element( v.mat ), layer = int( A.x ), uv = v.uv.mul( vec2( 1, - 1 ) ), c = S.color.sample( uv ).depth( layer ).toVar(), nr = S.normal.sample( uv ).depth( layer ).toVar(), q = uv.mul( 1024 ), mip = clamp( log2( max( max( dot( dFdx( q ), dFdx( q ) ), dot( dFdy( q ), dFdy( q ) ) ), 1 ) ).mul( .5 ), 0, 7 ), al = c.a.mul( mip.mul( .22 ).add( 1 ) ).toVar(), aw = max( dFdx( al ).abs().add( dFdy( al ).abs() ), 1e-3 ), cov = mix( clamp( al.sub( .42 ).div( aw ).add( .5 ), 0, 1 ), clamp( c.a.mul( 1.12 ).sub( .04 ), 0, 1 ), smoothstep( 1, 3, mip ) );
		// sprays drop out with distance, so those that stay close up the gaps; every spray draws its own lot, or ten half-open sprays in a row would hide no more than one
		const off = cameraPosition.distance( positionWorld ).div( S.detail ), more = smoothstep( DETAIL[ 2 ] * .8, DETAIL[ 2 ], off ).mul( .3 ).add( smoothstep( DETAIL[ 1 ] * .8, DETAIL[ 1 ], off ).mul( .7 ) ).add( 1 ); ditherOut( S, clamp( cov.mul( more ), 0, 1 ).mul( v.fade ), fract( dot( v.tint, vec3( 71.3, 37.7, 113.1 ) ) ) );
		const P = positionWorld, V = normalize( cameraPosition.sub( P ) ).toVar(), n0 = normalize( v.nrm ), n = toScene( n0 ).toVar(), E = v.vl, tint = pow( v.tint, vec3( 2.2 ) ).mul( 2 ), turn = clamp( nr.x.sub( .5 ).mul( 1.3 ).add( nr.y.sub( .5 ).mul( 1.6 ) ).add( 1 ), .35, 1.9 ), base = c.rgb.mul( tint ).mul( turn ).toVar();
		const thin = base.mul( vec3( 1.15, 1.35, .45 ) ), diffuse = base.mul( E ).mul( .72 ).add( thin.mul( E ).mul( .42 ) ).mul( nr.w.mul( nr.w ).mul( .8 ).add( .2 ) ), f = float( .04 ).add( pow( float( 1 ).sub( clamp( abs( dot( n, V ) ), 0, 1 ) ), 5 ).mul( .05 ) ), spec = S.probe( int( 0 ), reflect( V.negate(), select( dot( n, V ).lessThan( 0 ), n.negate(), n ) ), float( .45 ) ).mul( clamp( luminance( E ).div( max( mix( S.probeInfo.load( ivec2( 0, 1 ) ).w, S.probeInfo.load( ivec2( 0, 2 ) ).w, S.mixAB ), 1e-4 ) ), .03, 1 ) ).mul( f ).mul( nr.w ).mul( S.wet.mul( .5 ).add( .35 ) );
		return finish( S, diffuse.add( spec ), P );
	} )();
	return m;
}

// ---- water ----------------------------------------------------------------------------------------
export function waterMaterial( S, mirrorTexture, mirrorMatrix ) {
	const m = new THREE.MeshBasicNodeMaterial( { name: 'city water' } ), v = vertexData( S ), mir = texture( mirrorTexture ); m.fog = false; m.toneMapped = false;
	m.colorNode = Fn( () => {
		const P = positionWorld.toVar(), to = cameraPosition.sub( P ), dist = to.length().toVar(), V = to.div( dist ).toVar(), t = S.time;
		// four layers of ripples (bias: those finer than a pixel become blur, not speckles): slow swell, wind chop, shiver and, near the walker, fine wrinkles. Far away they turn into blur.
		const turned = vec2( P.x.mul( .82 ).sub( P.z.mul( .57 ) ), P.x.mul( .57 ).add( P.z.mul( .82 ) ) ), g = ( sc, sp, dx, dz ) => { const q = ( sc > 1 ? turned : P.xz ).mul( sc ).add( vec2( dx, dz ).mul( t.mul( sp ) ) ), a = S.noise.sample( q ).bias( 1.7 ), b = S.noise.sample( vec2( q.x.mul( 1.13 ).sub( q.y.mul( .77 ) ), q.x.mul( .77 ).add( q.y.mul( 1.13 ) ) ).add( vec2( .41, .13 ) ).sub( vec2( dz, dx ).mul( t.mul( sp * 1.3 ) ) ) ).bias( 1.7 ); return vec2( a.r.sub( b.r ), a.g.sub( b.g ) ); };
		const calm = S.noise.sample( P.xz.mul( .0045 ).add( t.mul( .0006 ) ) ).r.mul( .7 ).add( .55 ), s = g( .021, .0045, 1, .4 ).mul( .030 ).add( g( .115, .017, .6, - .8 ).mul( .042 ) ).add( g( .62, .06, - .3, .9 ).mul( .034 ) ).add( g( 2.3, .17, .8, .5 ).mul( float( .050 ).mul( clamp( float( 1 ).sub( dist.div( 34 ) ), 0, 1 ) ) ) ).mul( calm ).mul( S.wind.mul( .8 ).add( .72 ) ).toVar();
		const N = normalize( vec3( s.x, 1, s.y ) ).toVar(), nv = clamp( dot( N, V ), .01, 1 ), F = float( .02 ).add( float( .98 ).mul( pow( float( 1 ).sub( nv ), 5 ) ) );
		// the mirrored view, pulled apart vertically the way small ripples smear a reflection
		const clip = mirrorMatrix.mul( vec4( P.add( vec3( s.x, 0, s.y ).mul( min( dist, 60 ).mul( mix( float( 1.5 ), float( .42 ), smoothstep( 6, 48, dist ) ) ) ) ), 1 ) ), base = clip.xy.div( clip.w ).toVar(), uv0 = vec2( base.x, float( 1 ).sub( base.y ) ), jit = fract( interleavedGradientNoise( screenCoordinate.xy ).add( S.turn ) ).sub( .5 ), spread = float( .013 ).add( float( .034 ).mul( clamp( dist.div( 40 ), 0, 1 ) ).div( dist.mul( .02 ).add( 1 ) ) ), acc = vec3( 0 ).toVar();
		for ( let i = 0; i < 8; i ++ ) { const k = jit.add( i - 3.5 ).div( 4 ); acc.addAssign( min( mir.sample( clamp( uv0.add( vec2( k.mul( spread ).mul( .2 ), k.mul( spread ) ) ), .002, .998 ) ).level( 0 ).rgb, 60 ).mul( [ .055, .105, .155, .185, .185, .155, .105, .055 ][ i ] ) ); }
		const E = bakedLight( S, v, S._lt || ( S._lt = lightTextures( S ) ) ).E, deep = vec3( .030, .040, .030 ).mul( E ).mul( S.exposure ), out = acc.mul( F ).add( deep.mul( float( 1 ).sub( F ) ) ).toVar();
		const l = dist, f = float( 1 ).sub( exp( l.mul( S.haze ).negate() ) ); return vec4( mix( out, S.probe( int( 0 ), vec3( V.x.negate(), .035, V.z.negate() ), float( .6 ) ).mul( S.exposure ), f ), 1 );
	} )();
	return m;
}

// ---- sky --------------------------------------------------------------------------------------------
export function skyMaterial( S, texA, texB, cover ) {
	const m = new THREE.MeshBasicNodeMaterial( { name: 'city sky', side: THREE.BackSide, depthWrite: false } ), a = texture( texA ), b = texture( texB ); m.fog = false; m.toneMapped = false; m.userData = { a, b };
	m.colorNode = Fn( () => { const d = normalize( positionWorld.sub( cameraPosition ) ), w = toWorld( d ), u = float( .5 ).sub( w.y.atan( w.x ).div( 2 * Math.PI ) ), vv = float( .5 ).sub( clamp( w.z, - 1, 1 ).asin().div( Math.PI ) ).div( cover ), uv = vec2( u, clamp( vv, 0, .998 ) ); return vec4( min( mix( a.sample( uv ).level( 0 ).rgb, b.sample( uv ).level( 0 ).rgb, S.mixAB ).mul( S.exposure ), 90 ), 1 ); } )();
	return m;
}
