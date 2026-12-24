// Small signs of life that need no baked light: distant car lights and water dripping from the eaves.
import * as THREE from 'three/webgpu';
import { Fn, attribute, positionGeometry, cameraPosition, vec3, float, normalize, cross, exp, abs, varying, smoothstep } from 'three/tsl';
import { finish } from './shading.js';

const MAX_CARS = 900, MAX_DROPS = 220;
function sprites( S, n, name, shape, additive ) {
	const g = new THREE.InstancedBufferGeometry(); g.setAttribute( 'position', new THREE.BufferAttribute( new Float32Array( [ - 1, - 1, 0, 1, - 1, 0, 1, 1, 0, - 1, 1, 0 ] ), 3 ) ); g.setIndex( [ 0, 1, 2, 0, 2, 3 ] );
	const place = new THREE.InstancedBufferAttribute( new Float32Array( n * 4 ), 4 ), look = new THREE.InstancedBufferAttribute( new Float32Array( n * 4 ), 4 ); place.setUsage( THREE.DynamicDrawUsage ); look.setUsage( THREE.DynamicDrawUsage ); g.setAttribute( 'place', place ); g.setAttribute( 'look', look ); g.instanceCount = 0;
	const m = new THREE.MeshBasicNodeMaterial( { name, transparent: true, depthWrite: false, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending } ), a = attribute( 'place', 'vec4' ), c = varying( attribute( 'look', 'vec4' ) ), q = positionGeometry; m.fog = false; m.toneMapped = false;
	const to = normalize( cameraPosition.sub( a.xyz ) ), right = normalize( cross( vec3( 0, 1, 0 ), to ) ), up = cross( to, right ); m.positionNode = shape( a, right, up, q ); const uv = varying( q.xy );
	m.colorNode = Fn( () => finish( S, c.rgb, a.xyz ) )(); m.opacityNode = additive ? smoothstep( 1, .1, uv.length() ).mul( smoothstep( 1, .1, uv.length() ) ) : float( 1 ).sub( abs( uv.x ) ).mul( exp( uv.y.mul( - 1.2 ) ) ).mul( c.w ).clamp( 0, 1 );
	const mesh = new THREE.Mesh( g, m ); mesh.frustumCulled = false; mesh.name = name; mesh.renderOrder = 20; return { mesh, place, look, g };
}
export class Life {
	constructor( city, traffic ) {
		this.city = city; const S = city.shared; this.hide = traffic.hide_within || 55; this.cars = []; this.group = new THREE.Group(); this.group.name = 'life';
		for ( const r of traffic.roads ) {
			const p = r.path, d = [ 0 ]; for ( let i = 1; i < p.length; i ++ ) d.push( d[ i - 1 ] + Math.hypot( p[ i ][ 0 ] - p[ i - 1 ][ 0 ], p[ i ][ 1 ] - p[ i - 1 ][ 1 ] ) ); const len = d[ d.length - 1 ], lanes = Math.max( 1, Math.min( 4, r.lanes ) ), n = Math.round( len / 1000 * traffic.cars_per_km * lanes ); r.d = d; r.len = len;
			for ( let k = 0; k < n; k ++ ) { const lane = k % lanes, back = ! r.one_way && lane >= lanes / 2, side = r.one_way ? ( lane - ( lanes - 1 ) / 2 ) * 3.3 : ( lane % Math.max( 1, Math.ceil( lanes / 2 ) ) + .5 ) * 3.3 * ( back ? 1 : - 1 ); this.cars.push( { r, back, side, s: rand( k * 3.7 + len ) * len, v: r.speed * ( .75 + .45 * rand( k * 9.1 + len ) ), pick: rand( k + len * .37 ), tone: rand( k * 5.3 + len ) } ); }
		}
		this.light = sprites( S, MAX_CARS * 2, 'car lights', ( a, right, up, q ) => { const size = a.w.max( cameraPosition.distance( a.xyz ).mul( .0011 ) ); return a.xyz.add( right.mul( q.x ).add( up.mul( q.y ) ).mul( size ) ); }, true ); this.group.add( this.light.mesh );
		this.drop = sprites( S, MAX_DROPS, 'drips', ( a, right, up, q ) => a.xyz.add( right.mul( q.x.mul( .0022 ) ) ).add( vec3( 0, 1, 0 ).mul( q.y.mul( a.w ) ) ), false ); this.group.add( this.drop.mesh ); this.drops = []; this.next = 0;
	}
	update( camera, dt ) {
		const c = camera.position, city = this.city, amount = city.traffic, P = this.light.place.array, L = this.light.look.array; let n = 0;
		for ( const k of this.cars ) {
			if ( k.pick > amount || n >= MAX_CARS * 2 - 2 ) continue; const r = k.r; k.s = ( k.s + k.v * dt ) % r.len; const s = k.back ? r.len - k.s : k.s; let i = 1; while ( i < r.d.length - 1 && r.d[ i ] < s ) i ++; const a = r.path[ i - 1 ], b = r.path[ i ], u = ( s - r.d[ i - 1 ] ) / ( r.d[ i ] - r.d[ i - 1 ] || 1 ), dx = ( b[ 0 ] - a[ 0 ] ), dy = ( b[ 1 ] - a[ 1 ] ), l = Math.hypot( dx, dy ) || 1, ex = dx / l, ey = dy / l;
			const x = a[ 0 ] + dx * u - ey * k.side, y = a[ 1 ] + dy * u + ex * k.side, vx = c.x - x, vy = - c.z - y, d = Math.hypot( vx, vy ); if ( d < this.hide ) continue; const f = ( k.back ? - 1 : 1 ), face = ( vx * ex + vy * ey ) / d * f, fade = Math.min( 1, ( d - this.hide ) / 30 ) * Math.min( 1, Math.min( k.s, r.len - k.s ) / 12 ), front = face > 0, e = Math.abs( face ) * ( front ? Math.pow( Math.abs( face ), 3 ) * 1500 + 90 : 190 ) * fade * city.carLight, half = front ? .68 : .72;
			for ( const q of [ - half, half ] ) { P[ n * 4 ] = x - ey * q + ex * f * 2; P[ n * 4 + 1 ] = r.height + ( front ? .68 : .86 ); P[ n * 4 + 2 ] = - ( y + ex * q + ey * f * 2 ); P[ n * 4 + 3 ] = front ? .16 : .13; const w = front ? k.tone > .5 ? [ .9, .97, 1.1 ] : [ 1, .82, .56 ] : [ 1, .06, .03 ]; L[ n * 4 ] = w[ 0 ] * e; L[ n * 4 + 1 ] = w[ 1 ] * e; L[ n * 4 + 2 ] = w[ 2 ] * e; n ++; }
		}
		this.light.g.instanceCount = n; this.light.place.needsUpdate = this.light.look.needsUpdate = true;
		// drops fall from roof edges near the walker while everything is wet
		const wet = city.shared.wet.value, D = this.drop, dp = D.place.array, dl = D.look.array, E = city.eaves; this.next -= dt;
		if ( E.length && wet > .3 && this.next < 0 ) { this.next = .012 / wet; for ( let t = 0; t < 14; t ++ ) { const e = E[ Math.floor( Math.random() * E.length ) ], u = Math.round( Math.random() * 9 ) / 9 + ( Math.random() - .5 ) * .004, x = e[ 0 ] + ( e[ 2 ] - e[ 0 ] ) * u, y = e[ 1 ] + ( e[ 3 ] - e[ 1 ] ) * u; if ( Math.hypot( x - c.x, y + c.z ) < 26 && this.drops.length < MAX_DROPS ) { this.drops.push( { x, y, z: e[ 4 ], v: 0, floor: e[ 5 ] } ); break; } } }
		n = 0; const lum = city.dropLight; this.drops = this.drops.filter( q => { q.v = Math.min( 9, q.v + 9.8 * dt ); q.z -= q.v * dt; if ( q.z < q.floor ) { this.onDrip?.( q.x, q.y ); return false; } dp.set( [ q.x, q.z, - q.y, Math.max( .004, q.v * .009 ) ], n * 4 ); dl.set( [ lum, lum * 1.05, lum * 1.15, .5 ], n * 4 ); n ++; return true; } ); D.g.instanceCount = n; D.place.needsUpdate = D.look.needsUpdate = true;
	}
}
const rand = x => { const s = Math.sin( x * 12.9898 ) * 43758.5453; return s - Math.floor( s ); };
