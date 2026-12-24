// Reflections of the surroundings, photographed from hundreds of points along the walk (tools/probes.mjs).
// Only the points near the walker are kept on the graphics card. They are fetched as you go.
import * as THREE from 'three/webgpu';

const SLOTS = 64, REACH = 120, CELL = 2.5, GRID = 112, TOO_FAR = 22; // points in memory, metres, metres per cell, cells, metres

export class ProbeSet {
	constructor( store, states, renderer ) {
		Object.assign( this, { store, states, renderer } ); this.slots = new Array( SLOTS ).fill( null ); this.sheets = {}; this.data = new Float32Array( SLOTS * 3 * 4 ); this.box = new THREE.Vector4( 0, 0, 1, 1 );
		this.info = new THREE.DataTexture( this.data, SLOTS, 3, THREE.RGBAFormat, THREE.FloatType ); this.info.needsUpdate = true;
		this.cells = new Uint8Array( GRID * GRID * 4 ); this.grid = new THREE.DataTexture( this.cells, GRID, GRID, THREE.RGBAFormat ); this.grid.minFilter = this.grid.magFilter = THREE.NearestFilter; this.grid.needsUpdate = true;
	}
	/** one texture array per lighting state; layer 0 is the open sky, the others start as sky too */
	async open( state ) {
		const s = this.states[ state ].probes, t = await this.store.ktx( s.sky ), d = t.mipmaps[ 0 ].data, one = new Uint8Array( d.buffer, d.byteOffset, d.byteLength ), all = new Uint8Array( one.length * SLOTS ); for ( let i = 0; i < SLOTS; i ++ ) all.set( one, i * one.length );
		const a = new THREE.CompressedArrayTexture( [ { width: t.image.width, height: t.image.height, data: all } ], t.image.width, t.image.height, SLOTS, t.format, t.type ); a.colorSpace = THREE.NoColorSpace; a.wrapS = a.wrapT = THREE.ClampToEdgeWrapping; a.minFilter = a.magFilter = THREE.LinearFilter; a.needsUpdate = true; t.dispose();
		return { state, texture: a, layer: one.length, all, sky: one, light: s.sky_light };
	}
	put( sheet, slot, bytes ) {
		sheet.all.set( bytes, slot * sheet.layer ); const g = this.renderer.backend.get( sheet.texture ).texture, { width, height } = sheet.texture.image; if ( ! g ) { sheet.texture.needsUpdate = true; return; }
		const block = sheet.layer === width * height * 8 ? 1 : 4; this.renderer.backend.device.queue.writeTexture( { texture: g, origin: [ 0, 0, slot ] }, bytes, { bytesPerRow: width / block * ( block === 1 ? 8 : 16 ), rowsPerImage: height / block }, [ width, height, 1 ] );
	}
	async read( file ) { const t = await this.store.ktx( file ), d = t.mipmaps[ 0 ].data, b = new Uint8Array( d.buffer, d.byteOffset, d.byteLength ).slice(); t.dispose(); return b; }
	async start( state ) { this.a = this.b = await this.open( state ); this.table(); return this.a.texture; }
	/** the points near p, nearest first */
	near( state, p, reach = REACH ) { return this.states[ state ].probes.local.map( q => [ Math.hypot( q.at[ 0 ] - p.x, q.at[ 1 ] + p.z ), q ] ).filter( e => e[ 0 ] < reach ).sort( ( a, b ) => a[ 0 ] - b[ 0 ] ).slice( 0, SLOTS - 1 ).map( e => e[ 1 ] ); }
	/** fetch what is near, forget what is far. Resolves when all of it is in place */
	stream( p ) { this.where = p.clone(); return this.queue = ( this.queue || Promise.resolve() ).then( () => this.fetchNear() ); }
	async fetchNear() {
		if ( this.frozen ) return; const p = this.where, want = this.near( this.a.state, p ), keep = new Set( want ), todo = want.filter( q => ! this.slots.includes( q ) ), free = []; for ( let i = 1; i < SLOTS; i ++ ) if ( ! this.slots[ i ] || ! keep.has( this.slots[ i ] ) ) free.push( i );
		if ( ! todo.length && this.centre && this.centre.distanceTo( p ) < 60 ) return; const a = this.a;
		for ( let k = 0; k < todo.length; k += 6 ) {
			const some = todo.slice( k, k + 6 ), bytes = await Promise.all( some.map( q => this.read( q.file ).catch( e => { console.warn( e.message ); return null; } ) ) ); if ( this.frozen || this.a !== a ) return;
			some.forEach( ( q, i ) => { if ( ! bytes[ i ] ) return; const slot = free.shift(); this.slots[ slot ] = null; this.put( a, slot, bytes[ i ] ); this.slots[ slot ] = q; } ); this.table();
		}
		this.table();
	}
	/** the same points in another lighting state */
	async prepare( state ) {
		this.frozen = true; await this.queue; this.b = await this.open( state ); const L = this.states[ state ].probes.local, twin = q => L.find( e => Math.hypot( e.at[ 0 ] - q.at[ 0 ], e.at[ 1 ] - q.at[ 1 ], e.at[ 2 ] - q.at[ 2 ] ) < .6 ); this.twins = this.slots.map( q => q && twin( q ) || null );
		await Promise.all( this.twins.map( ( q, i ) => q && this.read( q.file ).then( b => this.put( this.b, i, b ) ).catch( e => console.warn( e.message ) ) ) ); this.table(); return this.b.texture;
	}
	swap() { const old = this.a; this.a = this.b; this.slots = this.twins; this.twins = null; this.frozen = false; this.table(); if ( old !== this.a ) old.texture.dispose(); if ( this.where ) this.stream( this.where ); }
	/** which point serves which spot on the ground: the two nearest and how they mix */
	table() {
		const p = this.where || new THREE.Vector3(), D = this.data, S = this.slots, on = []; this.centre = p.clone(); D.fill( 0 ); D[ ( SLOTS ) * 4 + 3 ] = this.a.light; D[ ( 2 * SLOTS ) * 4 + 3 ] = this.b.light;
		S.forEach( ( q, i ) => { if ( ! q ) return; on.push( [ q.at[ 0 ], - q.at[ 1 ], i ] ); const other = this.twins ? this.twins[ i ] : q; D.set( [ q.at[ 0 ], q.at[ 2 ], - q.at[ 1 ], 0 ], i * 4 ); D.set( [ q.lo[ 0 ], q.lo[ 2 ], - q.hi[ 1 ], q.light ], ( SLOTS + i ) * 4 ); D.set( [ q.hi[ 0 ], q.hi[ 2 ], - q.lo[ 1 ], other ? other.light : this.b.light ], ( 2 * SLOTS + i ) * 4 ); } );
		const x0 = Math.round( p.x / CELL - GRID / 2 ) * CELL, z0 = Math.round( p.z / CELL - GRID / 2 ) * CELL, C = this.cells; this.box.set( x0, z0, 1 / ( GRID * CELL ), 1 / ( GRID * CELL ) ); C.fill( 0 );
		for ( let j = 1, o; j < GRID - 1; j ++ ) for ( let i = 1; i < GRID - 1; i ++ ) {
			const x = x0 + ( i + .5 ) * CELL, z = z0 + ( j + .5 ) * CELL; let d0 = TOO_FAR * TOO_FAR, d1 = 1e9, a = 0, b = 0; for ( const [ px, pz, k ] of on ) { const d = ( px - x ) ** 2 + ( pz - z ) ** 2; if ( d < d0 ) { d1 = a ? d0 : d1; b = a || b; d0 = d; a = k; } else if ( d < d1 ) { d1 = d; b = k; } }
			if ( ! a ) continue; if ( ! b ) { b = a; d1 = 1e9; } o = ( j * GRID + i ) * 4; C[ o ] = a; C[ o + 1 ] = b; C[ o + 2 ] = Math.min( .5, d0 / Math.max( d0 + d1, 1e-6 ) ) * 255;
		}
		this.info.needsUpdate = true; this.grid.needsUpdate = true;
	}
}
