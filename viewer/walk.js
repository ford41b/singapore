// Walking: 1.65 m eye height, a little weight, collision with the city's simple shapes.
import * as THREE from 'three/webgpu';
const EYE = 1.65, RADIUS = .28, WALK = 1.45, FAST = 3.6;
export class Walker {
	constructor( camera, canvas, city ) {
		Object.assign( this, { camera, canvas, city } ); this.pos = new THREE.Vector3(); this.vel = new THREE.Vector2(); this.yaw = 0; this.pitch = 0; this.wantYaw = 0; this.wantPitch = 0; this.floor = null; this.keys = new Set(); this.enabled = false; this.stillFor = 0; this.dist = 0; this.indexAt = null;
		addEventListener( 'keydown', e => { if ( ! e.repeat && ! e.metaKey && ! e.ctrlKey ) this.keys.add( e.code ); } ); addEventListener( 'keyup', e => this.keys.delete( e.code ) ); addEventListener( 'blur', () => this.keys.clear() );
		canvas.addEventListener( 'click', () => { if ( this.enabled ) canvas.requestPointerLock?.()?.catch?.( () => {} ); } );
		addEventListener( 'mousemove', e => { if ( document.pointerLockElement !== canvas && ! ( this.drag && e.buttons & 1 ) ) return; this.wantYaw -= Math.max( - 120, Math.min( 120, e.movementX ) ) * .0021; this.wantPitch = Math.max( - 1.45, Math.min( 1.45, this.wantPitch - Math.max( - 120, Math.min( 120, e.movementY ) ) * .0021 ) ); } );
	}
	/** x east, y north (metres), heading in degrees clockwise from north */
	place( { at, heading = 0, pitch = 0 } ) { this.pos.set( at[ 0 ], 0, - at[ 1 ] ); this.floor = null; this.yaw = this.wantYaw = - heading * Math.PI / 180; this.pitch = this.wantPitch = pitch * Math.PI / 180; this.vel.set( 0, 0 ); this.settle(); this.apply(); }
	settle() { const h = this.ground( this.pos.x, - this.pos.z, this.floor ?? 1e3 ); if ( h !== null ) this.floor = h; }
	/** height of the highest walkable surface at (x east, y north) that is not a wall in front of us */
	ground( x, y, from ) { let best = null; for ( const w of this.city.walkable ) { if ( ! inside( w.poly, x, y ) ) continue; const z = heightOf( w, x, y ); if ( z <= from + .45 && ( best === null || z > best ) ) best = z; } return best; }
	blocked( x, y, z ) { for ( const c of this.near( x, y ) ) { if ( z + 1.7 < c.z0 || z + .35 > c.z1 ) continue; const q = push( c.poly, x, y, RADIUS ); if ( q ) return q; } return null; }
	near( x, y ) { const k = Math.round( x / 12 ) + ',' + Math.round( y / 12 ), n = this.city.colliders.length; if ( this._k !== k || this._n !== n ) { this._k = k; this._n = n; this._near = this.city.colliders.filter( c => { let a = 1e9, b = 1e9, d = - 1e9, e = - 1e9; for ( const p of c.poly ) { a = Math.min( a, p[ 0 ] ); b = Math.min( b, p[ 1 ] ); d = Math.max( d, p[ 0 ] ); e = Math.max( e, p[ 1 ] ); } return x > a - 14 && x < d + 14 && y > b - 14 && y < e + 14; } ); } return this._near; }
	update( dt ) {
		const k = this.keys, on = this.enabled, f = on ? ( k.has( 'KeyW' ) || k.has( 'ArrowUp' ) ? 1 : 0 ) - ( k.has( 'KeyS' ) || k.has( 'ArrowDown' ) ? 1 : 0 ) : 0, s = on ? ( k.has( 'KeyD' ) || k.has( 'ArrowRight' ) ? 1 : 0 ) - ( k.has( 'KeyA' ) || k.has( 'ArrowLeft' ) ? 1 : 0 ) : 0, L = Math.hypot( f, s ) || 1, v = k.has( 'ShiftLeft' ) || k.has( 'ShiftRight' ) ? FAST : WALK;
		const e = 1 - Math.exp( - dt * 24 ); const before = this.yaw + this.pitch; this.yaw += ( this.wantYaw - this.yaw ) * e; this.pitch += ( this.wantPitch - this.pitch ) * e;
		const sn = Math.sin( this.yaw ), cs = Math.cos( this.yaw ), wx = ( - sn * f + cs * s ) / L * v, wy = ( cs * f + sn * s ) / L * v, a = 1 - Math.exp( - dt * ( f || s ? 7 : 10 ) ); this.vel.x += ( wx - this.vel.x ) * a; this.vel.y += ( wy - this.vel.y ) * a;
		let x = this.pos.x + this.vel.x * dt, y = - this.pos.z + this.vel.y * dt; const z = this.floor ?? 0; for ( let i = 0; i < 3; i ++ ) { const q = this.blocked( x, y, z ); if ( ! q ) break; x = q[ 0 ]; y = q[ 1 ]; }
		let g = this.ground( x, y, z ); if ( g === null ) { const gx = this.ground( x, - this.pos.z, z ), gy = this.ground( this.pos.x, y, z ); if ( gx !== null ) { y = - this.pos.z; g = gx; } else if ( gy !== null ) { x = this.pos.x; g = gy; } else { x = this.pos.x; y = - this.pos.z; g = this.floor; } }
		const moved = Math.hypot( x - this.pos.x, y + this.pos.z ); this.dist += moved; this.pos.x = x; this.pos.z = - y; if ( g !== null ) { this.floor = g; this.pos.y += ( g - this.pos.y ) * ( 1 - Math.exp( - dt * 14 ) ); }
		this.stillFor = moved > 1e-4 || Math.abs( this.yaw + this.pitch - before ) > 1e-5 ? 0 : this.stillFor + dt; this.speed = moved / Math.max( dt, 1e-4 ); this.apply();
	}
	apply() { if ( this.pos.y === 0 && this.floor !== null ) this.pos.y = this.floor; const bob = Math.sin( this.dist * 4.3 ) * .009 * Math.min( 1, ( this.speed || 0 ) / 1.4 ); this.camera.position.set( this.pos.x, this.pos.y + EYE + bob, this.pos.z ); this.camera.rotation.set( this.pitch, this.yaw, 0, 'YXZ' ); }
	where() { const h = ( ( - this.yaw * 180 / Math.PI ) % 360 + 360 ) % 360; return { at: [ +this.pos.x.toFixed( 2 ), +( - this.pos.z ).toFixed( 2 ) ], heading: +h.toFixed( 1 ), pitch: +( this.pitch * 180 / Math.PI ).toFixed( 1 ) }; }
}
function inside( p, x, y ) { let r = false; for ( let i = 0, j = p.length - 1; i < p.length; j = i ++ ) if ( ( p[ i ][ 1 ] > y ) !== ( p[ j ][ 1 ] > y ) && x < ( p[ j ][ 0 ] - p[ i ][ 0 ] ) * ( y - p[ i ][ 1 ] ) / ( p[ j ][ 1 ] - p[ i ][ 1 ] ) + p[ i ][ 0 ] ) r = ! r; return r; }
function heightOf( w, x, y ) { return w.slope ? w.z + w.slope[ 0 ] * ( x - w.slope[ 2 ] ) + w.slope[ 1 ] * ( y - w.slope[ 3 ] ) : w.z; }
function push( p, x, y, r ) { const In = inside( p, x, y ); let best = 1e9, bx = 0, by = 0; for ( let i = 0, j = p.length - 1; i < p.length; j = i ++ ) { const ax = p[ j ][ 0 ], ay = p[ j ][ 1 ], dx = p[ i ][ 0 ] - ax, dy = p[ i ][ 1 ] - ay, t = Math.max( 0, Math.min( 1, ( ( x - ax ) * dx + ( y - ay ) * dy ) / ( dx * dx + dy * dy || 1 ) ) ), qx = ax + dx * t, qy = ay + dy * t, d = Math.hypot( x - qx, y - qy ); if ( d < best ) { best = d; bx = qx; by = qy; } } if ( ! In && best >= r ) return null; const d = best || 1e-4, s = In ? - ( r + best ) / d : r / d; return In ? [ bx + ( bx - x ) / d * r, by + ( by - y ) / d * r ] : [ bx + ( x - bx ) * s, by + ( y - by ) * s ]; }
