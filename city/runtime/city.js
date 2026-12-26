// loadCity(): the one function that puts the city into any three.js project.
import * as THREE from 'three/webgpu';
import { readPacked } from './files.js';
import { Life } from './life.js';
import { ProbeSet } from './probes.js';
import { Seen } from './seen.js';
import { TextureStore, pixel } from './textures.js';
import { Grass } from './grass.js';
import { Shared, solidMaterial, windowMaterial, leafMaterial, waterMaterial, skyMaterial, ownMaterial, GLOW, DETAIL, PROBE } from './shading.js';

const NEAR = 260, FAR = 420; // metres: areas load inside NEAR and are dropped beyond FAR (skyline areas are always kept; a district can say "seen_from": 700)
const CLOSE = [ 62, 100 ]; // the same for small parts: chairs, leaves, door handles
const WAIT = 25; // small parts further away than this do not hold up the first picture
const smooth = t => t * t * ( 3 - 2 * t );

export async function loadCity( { renderer, base = '/city/build/', transcoder = '/basis/', districts = null, state = 'blue-hour', textureSize = 1024, quick = true, onProgress = () => {}, show = null } ) {
	const manifest = await ( await fetch( base + 'manifest.json' ) ).json(); if ( ! manifest.states[ state ] ) throw new Error( `No lighting state "${state}". Available: ${Object.keys( manifest.states ).join( ', ' )}` );
	const city = new City( renderer, base, transcoder, manifest, districts || Object.keys( manifest.districts ), textureSize, onProgress ); city.show = show; city.quick = quick && textureSize > 512; await city.start( state ); return city;
}

class City {
	constructor( renderer, base, transcoder, manifest, districts, size, onProgress ) {
		Object.assign( this, { renderer, base, manifest, districts, size, onProgress } ); this.store = new TextureStore( renderer, base, transcoder ); this.group = new THREE.Group(); this.group.name = 'city'; this.chunks = new Map(); this.bytes = 0; this.time = 0; this.arrivals = new Set(); this.walking = false;
		for ( const id in manifest.chunks ) if ( districts.includes( id.split( '/' )[ 0 ] ) ) { const info = manifest.chunks[ id ], c = { id, info, status: 'none' }; this.chunks.set( id, c ); if ( info.close ) { const light = {}; for ( const s in info.light ) light[ s ] = { vert: info.light[ s ].close }; this.chunks.set( id + ' close-up', { id: id + ' close-up', parent: c, info: { file: info.close.file, light, lo: info.lo, hi: info.hi }, status: 'none' } ); } }
		this.places = districts.flatMap( d => ( manifest.districts[ d ].places || [] ).map( p => ( { ...p, district: d } ) ) );
	}
	async start( state ) {
		const M = this.manifest, layer = k => this.layers( k, this.quick ? 512 : this.size ); let n = 0; const tick = () => this.onProgress( ++ n / ( 2 * M.textures.length + 6 ) );
		const [ color, normal, sky, probes ] = await Promise.all( [ this.store.array( layer( 'c' ), { aniso: 8 }, tick ), this.store.array( layer( 'n' ), { aniso: 4 }, tick ), this.store.ktx( M.states[ state ].sky_file ), ( this.probes = new ProbeSet( this.store, M.states, this.renderer ) ).start( state ) ] );
		const S = this.shared = new Shared( M.surfaces, M.rooms, { color, normal, probeA: probes, probeB: probes, probeInfo: this.probes.info, probeGrid: this.probes.grid } ); S.show = this.show; S.gridBox.value = this.probes.box;
		this.skyTexture = { [ state ]: sky }; this.seen = await Seen.open( this.base, this.chunks );
		const sm = this.skyMat = skyMaterial( S, sky, sky, M.states[ state ].sky_cover ); this.sky = new THREE.Mesh( new THREE.SphereGeometry( 3000, 48, 24 ), sm ); this.sky.frustumCulled = false; this.sky.renderOrder = 10; this.sky.name = 'sky'; this.group.add( this.sky );
		// the river and bay act as one mirror, drawn from below the surface at half size
		this.waterLevel = 0; this.mirror = new THREE.RenderTarget( 8, 8, { type: THREE.HalfFloatType, depthBuffer: true } ); this.mirrorCamera = new THREE.PerspectiveCamera(); this.mirrorMatrix = new THREE.Matrix4();
		const { uniform } = await import( 'three/tsl' ); this.mirrorUniform = uniform( this.mirrorMatrix );
		this.materials = { solid: solidMaterial( S ), detail: solidMaterial( S, { detail: true } ), window: windowMaterial( S ), arriving: windowMaterial( S, { arriving: true } ), leaf: leafMaterial( S ), water: waterMaterial( S, this.mirror.texture, this.mirrorUniform ) };
		if ( M.traffic ) { this.life = new Life( this, M.traffic ); this.group.add( this.life.group ); }
		this.grass = new Grass( this ); this.group.add( this.grass.group );
		this.state = this.from = this.to = state; this.applied = this.numbers( state ); this.apply( this.applied );
	}
	layers( kind, size ) { return this.manifest.textures.map( t => `textures/${t}.${kind}.${size}.ktx2` ); }
	/** The first picture is drawn with smaller textures, which saves 60 MB of waiting. The full ones follow by themselves; this resolves when they are in place. */
	finest() {
		return this.finer ||= ( async () => { if ( ! this.quick ) return; for ( const [ kind, node, aniso ] of [ [ 'c', this.shared.color, 8 ], [ 'n', this.shared.normal, 4 ] ] ) { const t = await this.store.array( this.layers( kind, this.size ), { aniso } ), old = node.value; node.value = t; setTimeout( () => old.dispose(), 2000 ); } } )().catch( e => console.error( 'The finer textures did not load:', e ) );
	}
	// ---- lighting states
	numbers( id ) { const s = this.manifest.states[ id ]; return { glow: GLOW.map( g => s.glow[ g ] ?? 0 ), wet: s.wetness, puddles: s.puddles, haze: 3 / s.haze.visibility_m, officeLit: s.office_lit, wind: s.wind, ev: s.exposure.ev, auto: s.exposure.auto ?? .3, traffic: s.traffic ?? .7, carLight: s.car_light ?? 1, contrast: s.grade?.contrast ?? 1, saturation: s.grade?.saturation ?? 1, balance: s.grade?.tint ?? [ 1, 1, 1 ] }; }
	apply( a, b = a, t = 0 ) { const S = this.shared, L = ( x, y ) => x + ( y - x ) * t; a.glow.forEach( ( g, i ) => S.glow.array[ i ] = L( g, b.glow[ i ] ) ); S.wet.value = L( a.wet, b.wet ); S.puddles.value = L( a.puddles, b.puddles ); S.haze.value = L( a.haze, b.haze ); S.officeLit.value = L( a.officeLit, b.officeLit ); S.wind.value = L( a.wind, b.wind ); this.ev = L( a.ev, b.ev ); this.auto = L( a.auto, b.auto ); this.contrast = L( a.contrast, b.contrast ); this.saturation = L( a.saturation, b.saturation ); this.balance = a.balance.map( ( v, i ) => L( v, b.balance[ i ] ) ); this.traffic = L( a.traffic, b.traffic ); this.carLight = L( a.carLight, b.carLight ); this.dropLight = 1.2 * 2 ** this.ev * .55; }
	/** smoothly change the lighting; resolves when finished */
	async setState( id, seconds = 4 ) {
		if ( ! this.manifest.states[ id ] ) throw new Error( `No lighting state "${id}". Available: ${Object.keys( this.manifest.states ).join( ', ' )}` );
		if ( id === this.state || this.changing ) return; this.changing = true; const S = this.shared;
		this.skyTexture[ id ] ||= await this.store.ktx( this.manifest.states[ id ].sky_file ); const probes = await this.probes.prepare( id );
		await Promise.all( [ ...this.chunks.values() ].filter( c => c.status === 'ready' ).map( c => this.light( c, id, 'B' ) ) );
		this.to = id; this.skyMat.userData.b.value = this.skyTexture[ id ]; S.probeB.value = probes;
		const a = this.numbers( this.from ), b = this.numbers( id ); await new Promise( done => { this.fade = { t: 0, seconds, a, b, done }; } );
		// the new state becomes state A
		for ( const c of this.chunks.values() ) if ( c.status === 'ready' ) this.swap( c );
		this.skyMat.userData.a.value = this.skyTexture[ id ]; S.probeA.value = probes; S.mixAB.value = 0; this.probes.swap(); this.from = this.state = id; this.apply( b ); this.changing = false;
	}
	// ---- areas
	async load( c ) {
		c.status = 'loading';
		try {
			const { header, arrays: a } = await readPacked( this.base + c.info.file, n => this.bytes += n ), N = a.pos.length / 3, g = new THREE.BufferGeometry(), pos = new Float32Array( N * 3 ), uvm = new Float32Array( N * 3 ), data = new Uint32Array( N * 4 );
			for ( let i = 0; i < N; i ++ ) { pos[ i * 3 ] = a.pos[ i * 3 ] / 2048; pos[ i * 3 + 1 ] = a.pos[ i * 3 + 2 ] / 2048; pos[ i * 3 + 2 ] = - a.pos[ i * 3 + 1 ] / 2048; uvm[ i * 3 ] = a.uv[ i * 2 ] / 16384; uvm[ i * 3 + 1 ] = a.uv[ i * 2 + 1 ] / 16384; uvm[ i * 3 + 2 ] = a.base[ i ] / 256; data[ i * 4 ] = a.nrm[ i ]; data[ i * 4 + 1 ] = a.tint[ i ]; data[ i * 4 + 2 ] = a.luv[ i ]; data[ i * 4 + 3 ] = a.aux[ i ]; }
			g.setAttribute( 'position', new THREE.BufferAttribute( pos, 3 ) ); g.setAttribute( 'uvm', new THREE.BufferAttribute( uvm, 3 ) ); g.setAttribute( 'data', new THREE.BufferAttribute( data, 4 ) ); g.setAttribute( 'flag', new THREE.BufferAttribute( new Uint8Array( a.flag.buffer ), 4 ) ); g.setIndex( new THREE.BufferAttribute( new Uint32Array( a.index.buffer ), 1 ) );
			g.setAttribute( 'lightA', new THREE.BufferAttribute( new Uint32Array( N * 3 ), 3 ) ); g.setAttribute( 'lightB', new THREE.BufferAttribute( new Uint32Array( N * 3 ), 3 ) );
			const o = header.origin, lo = header.lo, hi = header.hi; c.geometry = g; c.header = header; c.verts = N; c.light = c.parent ? c.parent.light : {}; c.meshes = []; c.sphere = new THREE.Sphere().setFromPoints( [ new THREE.Vector3( lo[ 0 ] - o[ 0 ], lo[ 2 ] - o[ 2 ], o[ 1 ] - lo[ 1 ] ), new THREE.Vector3( hi[ 0 ] - o[ 0 ], hi[ 2 ] - o[ 2 ], o[ 1 ] - hi[ 1 ] ) ] );
			await this.light( c, this.state, 'A' ); if ( this.changing ) await this.light( c, this.to, 'B' );
			const box = new THREE.Box3( new THREE.Vector3( lo[ 0 ], lo[ 2 ], - hi[ 1 ] ), new THREE.Vector3( hi[ 0 ], hi[ 2 ], - lo[ 1 ] ) ); c.box = box;
			for ( const [ kind, detail, start, count ] of header.groups ) {
				const gg = new THREE.BufferGeometry(); for ( const k in g.attributes ) gg.setAttribute( k, g.attributes[ k ] ); gg.setIndex( g.index ); gg.setDrawRange( start, count ); gg.boundingSphere = c.sphere.clone();
				const m = new THREE.Mesh( gg, [ detail ? this.materials.detail : this.materials.solid, this.materials.window, this.materials.leaf, this.materials.water ][ kind ] ); m.position.set( o[ 0 ], o[ 2 ], - o[ 1 ] ); m.updateMatrixWorld(); m.matrixAutoUpdate = false; m.userData = { chunk: c.id, light: c.light, detail, box, kind }; m.name = c.id + [ '', ' windows', ' leaves', ' water' ][ kind ] + ( detail ? ' detail ' + detail : '' ); c.meshes.push( m ); this.group.add( m );
			}
			if ( c.info.route ) { const n = c.info.route.length; c.curve = new THREE.CatmullRomCurve3( c.info.route.map( p => new THREE.Vector3( p[ 0 ], 0, - p[ 1 ] ) ), true, 'centripetal' ); c.length = c.curve.getLength(); c.base = new THREE.Matrix4().makeTranslation( o[ 0 ], o[ 2 ], - o[ 1 ] ); c.turn = new THREE.Matrix4(); c.phase = [ ...c.id ].reduce( ( a, ch ) => ( a * 31 + ch.charCodeAt( 0 ) ) % 997, 7 ) / 997; for ( const m of c.meshes ) { m.frustumCulled = false; m.userData.box = c.sail = new THREE.Box3(); } this.move( c ); }
			// an area that turns up while someone is walking fades in; the see-through shader is only used until it is solid
			if ( this.walking && c.header ) { c.light.born = c.parent ? 1 : 0; for ( const m of c.meshes ) { const k = m.userData.kind, solid = m.material; if ( ! c.parent && k < 2 && ! m.userData.detail ) { m.material = k ? this.materials.arriving : this.materials.detail; m.userData.after = solid; } } this.arrivals.add( c ); }
			c.status = 'ready';
		} catch ( e ) { c.status = 'failed'; console.error( `Area ${c.id}:`, e ); }
	}
	async light( c, state, slot ) {
		const l = c.info.light[ state ]; if ( ! l ) { console.warn( `Area ${c.id} has no light for ${state}: it keeps the light it has. Run npm run world:build -- --state ${state}` ); if ( slot === 'B' ) { const g = c.geometry.attributes, L = c.light; g.lightB.array.set( g.lightA.array ); g.lightB.needsUpdate = true; if ( ! c.parent ) { L.mapB = L.mapA; L.dirB = L.dirA; } } return; }
		const [ { arrays: a }, map, dir ] = await Promise.all( [ readPacked( this.base + l.vert, n => this.bytes += n ), l.map && this.store.ktx( l.map ), l.dir && this.store.ktx( l.dir ) ] ), at = c.geometry.attributes[ 'light' + slot ], d = at.array, N = c.verts;
		for ( let i = 0; i < N; i ++ ) { d[ i * 3 ] = a.rg[ i ]; d[ i * 3 + 1 ] = a.b[ i ]; d[ i * 3 + 2 ] = a.dir[ i ]; } at.needsUpdate = true; if ( map ) { c.light[ 'map' + slot ] = map; c.light[ 'dir' + slot ] = dir; }
	}
	swap( c ) { const a = c.geometry.attributes, L = c.light; a.lightA.array.set( a.lightB.array ); a.lightA.needsUpdate = true; if ( c.parent ) return; if ( L.mapA !== L.mapB ) { L.mapA?.dispose(); L.dirA?.dispose(); L.mapA = L.mapB; L.dirA = L.dirB; } }
	drop( c ) { for ( const m of c.meshes ) { this.group.remove( m ); m.geometry.dispose(); m.dispatchEvent( { type: 'dispose' } ); }          // the last one matters: three.js keeps every mesh ever drawn on the list of its material, with all its data, until the mesh says it is gone
		 c.geometry.dispose(); if ( ! c.parent ) for ( const k in c.light ) c.light[ k ]?.dispose?.(); c.meshes = []; c.geometry = null; c.status = 'none'; }
	isSeen( c ) { return !! c.curve || !! c.info.route || this.seen.has( ( c.parent || c ).id ); }
	distance( c, p ) { const { lo, hi } = c.info, dx = Math.max( lo[ 0 ] - p.x, 0, p.x - hi[ 0 ] ), dy = Math.max( lo[ 1 ] + p.z, 0, - p.z - hi[ 1 ] ); return Math.hypot( dx, dy ); }
	/** loads what is near, drops what is far. Resolves when everything near is in place. */
	async stream( p ) {
		this.seen.from( p ); const want = []; for ( const c of this.chunks.values() ) { const d = c.info.always ? 0 : this.distance( c, p ), seen = this.manifest.districts[ c.id.split( '/' )[ 0 ] ].seen_from || NEAR, [ near, far ] = c.parent ? CLOSE : [ seen, Math.max( FAR, seen * 1.25 ) ]; if ( c.status === 'none' && d < near ) want.push( [ d + ( c.parent ? .5 : 0 ) + ( this.isSeen( c ) && ! ( c.parent && d > WAIT ) ? 0 : 1e4 ), c ] ); else if ( c.status === 'ready' && d > far && ! this.changing ) this.drop( c ); }
		// what can be seen from here comes first and is waited for; the rest follows quietly
		want.sort( ( a, b ) => a[ 0 ] - b[ 0 ] ); let shown; const first = new Promise( done => shown = done ); this.queue = ( this.queue || Promise.resolve() ).then( async () => { for ( const [ d, c ] of want ) { if ( d >= 1e4 ) shown(); if ( c.status === 'none' && ( ! c.parent || c.parent.status === 'ready' ) ) await this.load( c ); } shown(); } ); first.then( () => { this.firstPicture ||= performance.now(); this.finest(); } ); return Promise.all( [ first, this.probes.stream( p ) ] );
	}
	/** boats and other things with a route: once round takes length / speed seconds */
	move( c ) {
		const u = ( c.phase + this.time * c.info.speed / c.length ) % 1, p = c.curve.getPointAt( u ), t = c.curve.getTangentAt( u ), a = Math.atan2( - t.z, t.x ), w = this.time + c.phase * 60, q = new THREE.Quaternion().setFromEuler( new THREE.Euler( Math.sin( w * .9 ) * .012, a, Math.sin( w * .63 ) * .006, 'YXZ' ) );
		p.y = Math.sin( w * .8 ) * .025; c.turn.compose( p, q, new THREE.Vector3( 1, 1, 1 ) ).multiply( c.base ); c.sail.setFromCenterAndSize( p, new THREE.Vector3( 14, 6, 14 ) ); for ( const m of c.meshes ) { m.matrix.copy( c.turn ); m.matrixWorld.copy( c.turn ); }
	}
	/** call once per frame, before drawing */
	update( camera, dt ) {
		const S = this.shared; this.time += dt; S.time.value = this.time; this.sky.position.copy( camera.position ); this.sky.updateMatrixWorld();
		if ( this.fade ) { const f = this.fade; f.t = Math.min( 1, f.t + dt / f.seconds ); S.mixAB.value = smooth( f.t ); this.apply( f.a, f.b, smooth( f.t ) ); if ( f.t >= 1 ) { this.fade = null; f.done(); } }
		if ( ! this._last || this._last.distanceTo( camera.position ) > 4 ) { ( this._last ||= new THREE.Vector3() ).copy( camera.position ); this.stream( camera.position ); }
		for ( const c of this.arrivals ) { c.light.born = Math.min( 1, ( c.light.born ?? 0 ) + dt / 1.4 ); if ( c.light.born >= 1 || c.status !== 'ready' ) { for ( const m of c.meshes ) if ( m.userData.after ) { m.material = m.userData.after; m.userData.after = null; } this.arrivals.delete( c ); } }
		for ( const c of this.chunks.values() ) if ( c.curve && c.status === 'ready' ) this.move( c );
		this.seen.from( camera.position ); for ( const c of this.chunks.values() ) { const seen = this.isSeen( c ); for ( const m of c.meshes || [] ) m.visible = seen && ( ! m.userData.detail || m.userData.box.distanceToPoint( camera.position ) < DETAIL[ m.userData.detail ] * S.detail.value ); }
		this.life?.update( camera, dt ); this.grass.update( camera ); this.drawMirror( camera );
	}
	/** roof edges that drip after rain: [ x0, y0, x1, y1, height, ground ] */
	get eaves() { const n = [ ...this.chunks.values() ].filter( c => c.status === 'ready' ).length; if ( this._en !== n ) { this._en = n; this._eaves = [ ...this.chunks.values() ].filter( c => c.status === 'ready' ).flatMap( c => c.info.eaves || [] ); } return this._eaves; }
	/** water jets of the areas that are loaded: [ x, y, height, speed east, speed north, speed up, seconds in the air, half width ] */
	get jets() { return [ ...this.chunks.values() ].filter( c => c.status === 'ready' ).flatMap( c => c.info.jets || [] ); }
	drawMirror( camera ) {
		const r = this.renderer, S = this.shared; let water = false; for ( const c of this.chunks.values() ) for ( const m of c.meshes || [] ) if ( m.userData.kind === 3 ) water = true; if ( ! water ) return;
		const size = r.getDrawingBufferSize( new THREE.Vector2() ), k = this.mirrorScale || .5, w = Math.max( 8, Math.round( size.x * k ) ), h = Math.max( 8, Math.round( size.y * k ) ); if ( this.mirror.width !== w || this.mirror.height !== h ) this.mirror.setSize( w, h );
		const v = this.mirrorCamera, y = this.waterLevel, d = new THREE.Vector3( 0, 0, - 1 ).transformDirection( camera.matrixWorld ), up = new THREE.Vector3( 0, 1, 0 ).transformDirection( camera.matrixWorld ), pos = new THREE.Vector3().setFromMatrixPosition( camera.matrixWorld );
		v.position.set( pos.x, 2 * y - pos.y, pos.z ); v.up.set( up.x, - up.y, up.z ); v.lookAt( pos.x + d.x, 2 * y - pos.y - d.y, pos.z + d.z ); v.projectionMatrix.copy( camera.projectionMatrix ); v.projectionMatrixInverse.copy( camera.projectionMatrixInverse ); v.near = camera.near; v.far = camera.far; v.updateMatrixWorld();
		this.mirrorMatrix.set( .5, 0, 0, .5, 0, .5, 0, .5, 0, 0, 1, 0, 0, 0, 0, 1 ).multiply( v.projectionMatrix ).multiply( v.matrixWorldInverse ); this.mirrorUniform.value = this.mirrorMatrix;
		const hidden = []; for ( const c of this.chunks.values() ) for ( const m of c.meshes || [] ) if ( m.visible && ( m.userData.kind === 3 || ( m.userData.detail > 1 && m.userData.detail < 4 ) ) ) { m.visible = false; hidden.push( m ); }
		const keep = { rt: r.getRenderTarget(), mrt: r.getMRT(), ssr: S.ssr.value }; S.ssr.value = 0; S.mirror.value = 1; this.grass.group.visible = false; r.setMRT( null ); r.setRenderTarget( this.mirror ); r.render( this.scene || this.group, v ); r.setRenderTarget( keep.rt ); r.setMRT( keep.mrt ); S.ssr.value = keep.ssr; S.mirror.value = 0; this.grass.group.visible = true; for ( const m of hidden ) m.visible = true;
	}
	/** the object in the middle of the view (or along any ray): { id, point, distance } */
	pick( raycaster ) {
		let best = null; const ray = new THREE.Ray(), a = new THREE.Vector3(), b = new THREE.Vector3(), d = new THREE.Vector3(), hit = new THREE.Vector3();
		for ( const c of this.chunks.values() ) { if ( c.status !== 'ready' || c.curve || ! raycaster.ray.intersectsBox( c.box ) ) continue; const o = c.header.origin, p = c.geometry.attributes.position.array, ix = c.geometry.index.array, R = c.header.ranges, kinds = c.header.groups; ray.copy( raycaster.ray ); ray.origin.sub( d.set( o[ 0 ], o[ 2 ], - o[ 1 ] ) );
			for ( let k = 0; k < R.length; k ++ ) { const end = k + 1 < R.length ? R[ k + 1 ][ 0 ] : ix.length / 3, box = ( R[ k ][ 2 ] ||= this.rangeBox( p, ix, R[ k ][ 0 ], end ) ); if ( ! ray.intersectsBox( box ) ) continue;
				for ( let t = R[ k ][ 0 ]; t < end; t ++ ) { a.fromArray( p, ix[ t * 3 ] * 3 ); b.fromArray( p, ix[ t * 3 + 1 ] * 3 ); d.fromArray( p, ix[ t * 3 + 2 ] * 3 ); if ( ray.intersectTriangle( a, b, d, false, hit ) ) { const D = hit.distanceTo( ray.origin ); if ( ! best || D < best.distance ) best = { id: c.header.ids[ R[ k ][ 1 ] ], distance: D, point: raycaster.ray.at( D, new THREE.Vector3() ) }; } } } }
		return best;
	}
	rangeBox( p, ix, s, e ) { const b = new THREE.Box3(), v = new THREE.Vector3(); for ( let i = s * 3; i < e * 3; i ++ ) b.expandByPoint( v.fromArray( p, ix[ i ] * 3 ) ); return b; }
	/** ground height in metres above the river at x east, y north */
	/** a material for things of your own that takes the city's light: { color, map, roughness, metalness } */
	material( look ) { return ownMaterial( this.shared, look ); }
	groundHeight( x, y ) { const t = this.manifest.terrain; if ( ! t ) return 0; this._z ||= new Int16Array( Uint8Array.from( atob( t.data ), c => c.charCodeAt( 0 ) ).buffer ); const u = Math.max( 0, Math.min( t.w - 1.001, ( x - t.x ) / t.cell ) ), v = Math.max( 0, Math.min( t.h - 1.001, ( y - t.y ) / t.cell ) ), i = Math.floor( u ), j = Math.floor( v ), a = u - i, b = v - j, Z = ( p, q ) => this._z[ q * t.w + p ] / 100; return ( Z( i, j ) * ( 1 - a ) + Z( i + 1, j ) * a ) * ( 1 - b ) + ( Z( i, j + 1 ) * ( 1 - a ) + Z( i + 1, j + 1 ) * a ) * b; }
	/** an open spot to look at something of a given size from: tries a ring of directions and keeps the clearest */
	nearestOpen( c, size ) {
		const d = Math.max( 3, size * .95 ); let best = null; const ray = new THREE.Raycaster();
		for ( let i = 0; i < 16; i ++ ) { const a = i / 16 * Math.PI * 2, p = new THREE.Vector3( c.x + Math.cos( a ) * d, 0, c.z + Math.sin( a ) * d ); p.y = Math.max( this.groundHeight( p.x, - p.z ) + 1.65, c.y > 12 ? c.y * .55 : 0 ); const v = p.clone().sub( c ), L = v.length(); ray.set( p, v.clone().negate().normalize() ); const h = this.pick( ray ), clear = h ? h.distance / L : 1; if ( ! best || clear > best.clear + .02 ) best = { clear, p }; }
		return best.p;
	}
	/** simple shapes to bump into: [{ id, box: [x0,y0,x1,y1] or poly, z0, z1 }] in metres, x east, y north */
	get colliders() { return [ ...this.chunks.values() ].flatMap( c => c.info.colliders || [] ); }
	/** where people can walk: polygons with a height, x east, y north */
	get walkable() { return [ ...this.chunks.values() ].flatMap( c => c.info.walkable || [] ).concat( this.manifest.edges || [] ); }
}
