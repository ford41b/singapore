// The picture: temporal upscaling, wet-ground reflections, bloom, exposure, film curve and grain.
import * as THREE from 'three/webgpu';
import { cameraPosition, Fn, If, Loop, Break, pass, mrt, output, velocity, uniform, texture, vec2, vec3, vec4, float, int, mix, max, min, clamp, step, smoothstep, dot, cross, normalize, reflect, sqrt, cos, sin, select, abs, pow, fract, luminance, screenCoordinate, screenUV, interleavedGradientNoise, positionView, renderOutput, log2, exp2, uv, convertToTexture } from 'three/tsl';
import { taau } from 'three/addons/tsl/display/TAAUNode.js';
import { sharpen } from 'three/addons/tsl/display/SharpenNode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';

const STEPS = 22;
export class Look {
	constructor( renderer, scene, camera, city ) {
		Object.assign( this, { renderer, scene, camera, city } ); const S = city.shared; city.scene = scene; this.scale = .6; this.adapt = 0; this.wantScale = .6; this.inFlight = 0; this.most = 6;
		const p = this.pass = pass( scene, camera ); p.setMRT( mrt( { output, velocity: vec4( velocity.xy, positionView.z.negate(), 1 ) } ) ); p.setResolutionScale( this.scale );
		const color = p.getTextureNode( 'output' ), depth = p.getTextureNode( 'depth' ), vel = p.getTextureNode( 'velocity' ); p.getTexture( 'velocity' ).type = THREE.HalfFloatType; p.getPreviousTextureNode( 'output' ); p.getPreviousTextureNode( 'velocity' );
		this.lastColor = texture( p.getTexture( 'output' ) ); this.lastInfo = texture( p.getTexture( 'velocity' ) ); this.lastExposure = uniform( 1 ); S.trace = this.trace( S );
		const up = this.up = taau( color, depth, vel, camera ); up.currentFrameWeight = this.share = uniform( .025 ); const sharp = sharpen( up.getTextureNode(), .25 ), glow = this.bloom = bloom( up.getTextureNode(), .055, .6, 1.2 );
		this.grain = uniform( .5 ); this.frame = uniform( 0 ); this.fade = uniform( 1 ); this.contrast = uniform( 1 ); this.saturation = uniform( 1 ); this.balance = uniform( new THREE.Vector3( 1, 1, 1 ) );
		this.pipeline = new THREE.RenderPipeline( renderer ); this.pipeline.outputColorTransform = false;
		this.pipeline.outputNode = Fn( () => {
			const c = max( sharp.rgb, 0 ).add( glow.rgb ).toVar(), q = screenUV.sub( .5 ); c.mulAssign( float( 1 ).sub( dot( q, q ).mul( .34 ) ) );
			const o = renderOutput( vec4( c.mul( this.balance ), 1 ), THREE.AgXToneMapping, THREE.SRGBColorSpace ).rgb.toVar(); const l = luminance( o ); o.assign( max( mix( vec3( l ), o, this.saturation.mul( 1.12 ) ), 0 ) ); o.assign( mix( o, o.mul( o ).mul( float( 3 ).sub( o.mul( 2 ) ) ), this.contrast.mul( .16 ) ) );
			const n = fract( sin( dot( screenCoordinate.xy.add( this.frame.mul( 17.3 ) ), vec2( 12.9898, 78.233 ) ) ).mul( 43758.5453 ) ).sub( .5 ); o.addAssign( n.mul( .035 ).mul( this.grain ).mul( float( 1 ).sub( l.mul( .7 ) ) ) );
			return vec4( clamp( o, 0, 1 ).mul( this.fade ), 1 );
		} )();
		this.meter = new THREE.RenderTarget( 16, 16, { type: THREE.HalfFloatType, depthBuffer: false } ); const mm = new THREE.MeshBasicNodeMaterial(); mm.fragmentNode = Fn( () => { const acc = float( 0 ).toVar(); for ( let i = 0; i < 4; i ++ ) acc.addAssign( log2( max( luminance( this.lastColor.sample( uv().add( vec2( ( i % 2 ) - .5, ( i >> 1 ) - .5 ).mul( .028 ) ) ).level( 0 ).rgb ), 1e-4 ) ) ); return vec4( acc.div( 4 ), 0, 0, 1 ); } )(); this.meterQuad = new THREE.QuadMesh( mm );
	}
	/** reflections of what is on screen, marched against the previous frame; used on wet ground */
	trace( S ) {
		return ( { P, R, N, V, rough, ground, spec } ) => {
			If( S.ssr.mul( ground ).greaterThan( .5 ).and( rough.lessThan( .42 ) ), () => {
				const u1 = fract( interleavedGradientNoise( screenCoordinate.xy ).add( S.turnA ) ), u2 = fract( interleavedGradientNoise( screenCoordinate.yx.add( 41.3 ) ).add( S.turnB ) ), u3 = fract( interleavedGradientNoise( screenCoordinate.xy.add( vec2( 17.7, 5.1 ) ) ).add( S.turn ) );
				const a = rough.mul( rough ), k = u1.mul( .36 ), ct = sqrt( float( 1 ).sub( k ).div( float( 1 ).add( a.mul( a ).sub( 1 ).mul( k ) ) ) ), st = sqrt( max( float( 1 ).sub( ct.mul( ct ) ), 0 ) ), ph = u2.mul( Math.PI * 2 ), T = normalize( cross( N, vec3( .31, .2, .93 ) ) ), B = cross( N, T ), H = normalize( T.mul( cos( ph ).mul( st ) ).add( B.mul( sin( ph ).mul( st ) ) ).add( N.mul( ct ) ) ), D = reflect( V.negate(), H ).toVar(); D.y.assign( abs( D.y ).add( .002 ) );
				const o = P.add( vec3( 0, .015, 0 ) ), t = u3.mul( .10 ).add( .10 ).toVar(), last = float( 0 ).toVar(), hit = vec3( 0 ).toVar();
				const project = q => { const c = S.prevViewProj.mul( vec4( q, 1 ) ); return vec3( c.x.div( c.w ).mul( .5 ).add( .5 ), float( .5 ).sub( c.y.div( c.w ).mul( .5 ) ), c.w ); };
				Loop( STEPS, () => {
					const s = project( o.add( D.mul( t ) ) ).toVar(); If( s.z.lessThan( .1 ).or( s.x.lessThan( 0 ) ).or( s.x.greaterThan( 1 ) ).or( s.y.lessThan( 0 ) ).or( s.y.greaterThan( 1 ) ), () => { Break(); } );
					const z = this.lastInfo.sample( s.xy ).level( 0 ).z.toVar(), gap = s.z.sub( z ); If( z.greaterThan( .01 ).and( gap.greaterThan( 0 ) ).and( gap.lessThan( t.sub( last ).mul( 1.6 ).add( .25 ) ) ), () => { hit.assign( vec3( s.xy, 1 ) ); Break(); } );
					last.assign( t ); t.mulAssign( 1.36 );
				} );
				If( hit.z.greaterThan( .5 ), () => {
					const lo = last.toVar(), hi = t.toVar(); Loop( 4, () => { const m = lo.add( hi ).mul( .5 ), s = project( o.add( D.mul( m ) ) ), z = this.lastInfo.sample( s.xy ).level( 0 ).z; const inside = s.z.greaterThan( z ); hi.assign( select( inside, m, hi ) ); lo.assign( select( inside, lo, m ) ); hit.xy.assign( s.xy ); } );
					const e = min( min( hit.x, float( 1 ).sub( hit.x ) ).mul( 12 ), min( hit.y, float( 1 ).sub( hit.y ) ).mul( 14 ) ), w = clamp( e, 0, 1 ).mul( smoothstep( .42, .3, rough ) ); 
					// eight taps around the hit, wider for rougher ground and longer paths: taps are cheap and rays are not, so they carry most of the blur and little noise is left for the temporal filter
					const wide = rough.mul( .5 ).mul( t.div( t.add( P.distance( cameraPosition ) ) ) ).add( .0006 ), sum = vec3( 0 ).toVar(), weight = float( 0 ).toVar(); for ( let i = 0; i < 8; i ++ ) { const g = u3.add( i * .618034 ).mul( Math.PI * 2 ), c = min( this.lastColor.sample( hit.xy.add( vec2( cos( g ).mul( .5 ), sin( g ) ).mul( wide ).mul( Math.sqrt( ( i + .5 ) / 8 ) * 1.15 ) ) ).level( 0 ).rgb, 18 ), k = float( 1 ).div( luminance( c ).mul( .35 ).add( 1 ) ); sum.addAssign( c.mul( k ) ); weight.addAssign( k ); }
					spec.assign( mix( spec, sum.div( weight ).div( this.lastExposure ), w ) );
				} );
			} );
		};
	}
	/** cost follows this: share of full resolution that is really drawn */
	// how far to open or close: bright rooms and stalls are toned down more readily than the dark is brightened
	get aim() { const w = this.wantAdapt ?? 0; return w * Math.min( 1, this.city.auto * ( w < 0 ? 1.9 : 1 ) ); }
	setScale( s ) { if ( Math.abs( s - this.scale ) > .004 ) { this.scale = s; this.pass.setResolutionScale( s ); } }
	/** the graphics chip is this far behind: draw nothing new until it has caught up, or unfinished frames pile up in its memory */
	get behind() { return this.inFlight >= this.most; }
	render( dt ) {
		if ( this.behind ) return;
		const S = this.city.shared, r = this.renderer, c = this.camera; this.adapt += ( this.aim - this.adapt ) * Math.min( 1, dt * 1.2 );
		this.contrast.value = this.city.contrast; this.saturation.value = this.city.saturation; this.balance.value.fromArray( this.city.balance ); this.lastExposure.value = S.exposure.value; S.exposure.value = 1 / ( 1.2 * 2 ** ( this.city.ev - this.adapt ) );
		c.updateMatrixWorld(); this.viewProj ||= new THREE.Matrix4(); S.prevViewProj.value.copy( this.viewProj ); S.viewProj.value.multiplyMatrices( c.projectionMatrix, c.matrixWorldInverse ); S.prevTime.value = S.time.value; this.city.update( c, dt );
		this.lastColor.value = this.pass.getTexture( 'output' ); this.lastInfo.value = this.pass.getTexture( 'velocity' ); this.frame.value = ( this.frame.value + 1 ) % 1024;
		const n = this.count = ( this.count || 0 ) + 1; S.turn.value = S.turnA.value = n * .5698402910 % 1; S.turnB.value = n * .6180339887 % 1;          // steps that fill the gaps between earlier ones, so noise averages out in few frames
		// How much one new frame counts. After a jump the frames are averaged evenly, so the picture is clean within a few of them; after a walk it settles quickly; then it changes slowly.
		const at = c.matrixWorld.elements, was = this.was ||= new Float32Array( 16 ).fill( 1e9 ), far = Math.hypot( at[ 12 ] - was[ 12 ], at[ 13 ] - was[ 13 ], at[ 14 ] - was[ 14 ] ), turned = Math.abs( at[ 8 ] - was[ 8 ] ) + Math.abs( at[ 9 ] - was[ 9 ] ) + Math.abs( at[ 10 ] - was[ 10 ] ); was.set( at );
		const moving = far > 2e-4 || turned > 2e-5; this.age = far > 3 || turned > .5 ? 0 : Math.min( this.age + 1, moving ? 30 : 63 ); this.share.value = Math.min( 1, Math.max( .025, 1.6 / ( this.age + 1 ) ) );          // 1.6: the upscaler's filter takes a new frame for less than it is
		this.pipeline.render(); this.inFlight ++; const done = () => { this.inFlight --; }; r.backend.device.queue.onSubmittedWorkDone().then( done, done ); this.viewProj.multiplyMatrices( c.projectionMatrix, c.matrixWorldInverse );
		if ( ! this.metering && ( this.tick = ( this.tick || 0 ) + 1 ) % 12 === 0 ) this.measure();
	}
	async measure() {
		this.metering = true; const r = this.renderer; try { this.lastColor.value = this.pass.getTexture( 'output' ); const keep = r.getRenderTarget(); r.setRenderTarget( this.meter ); this.meterQuad.render( r ); r.setRenderTarget( keep ); const px = await r.readRenderTargetPixelsAsync( this.meter, 0, 0, 16, 16 ), f = px instanceof Uint16Array ? i => THREE.DataUtils.fromHalfFloat( px[ i ] ) : i => px[ i ]; let s = 0, w = 0; for ( let y = 0; y < 16; y ++ ) for ( let x = 0; x < 16; x ++ ) { const k = 1.4 - Math.hypot( x - 7.5, y - 7.5 ) / 10; s += f( ( y * 16 + x ) * 4 ) * k; w += k; } this.average = 2 ** ( s / w ); this.wantAdapt = Math.max( - 1.8, Math.min( .9, Math.log2( .13 / this.average ) + this.adapt ) ); } catch ( e ) { console.warn( e ); } this.metering = false;
	}
}
