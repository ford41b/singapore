// Quiet ambience made in the browser: water against the quay, distant traffic, insects in the trees, drips. No recordings.
const near = ( list, x, y, falloff ) => { let s = 0; for ( const p of list ) { const d = Math.hypot( p[ 0 ] - x, p[ 1 ] - y ); if ( d < falloff * 5 ) s = Math.max( s, Math.exp( - d / falloff ) ); } return s; };
export class Sound {
	constructor( city ) { this.city = city; this.src = city.manifest.sounds || { water: [], insects: [] }; this.roads = ( city.manifest.traffic?.roads || [] ).flatMap( r => r.path ); this.on = false; }
	start() {
		if ( this.on ) return; const A = this.ctx = new ( window.AudioContext || window.webkitAudioContext )(); this.on = true; const out = this.out = A.createGain(); out.gain.value = 0; out.gain.linearRampToValueAtTime( .5, A.currentTime + 4 ); out.connect( A.destination );
		const N = A.sampleRate * 6, make = brown => { const b = A.createBuffer( 2, N, A.sampleRate ); for ( let c = 0; c < 2; c ++ ) { const d = b.getChannelData( c ); let l = 0; for ( let i = 0; i < N; i ++ ) { const w = Math.random() * 2 - 1; if ( brown ) { l = ( l + .02 * w ) / 1.02; d[ i ] = l * 3.5; } else d[ i ] = w; } const F = 4000; for ( let i = 0; i < F; i ++ ) { const t = i / F; d[ i ] = d[ i ] * t + d[ N - F + i ] * ( 1 - t ); } } return b; }, white = make( false ), brown = make( true );
		const chain = ( buffer, rate, ...f ) => { const s = A.createBufferSource(); s.buffer = buffer; s.loop = true; s.playbackRate.value = rate; let n = s; for ( const [ type, freq, q ] of f ) { const b = A.createBiquadFilter(); b.type = type; b.frequency.value = freq; b.Q.value = q; n.connect( b ); n = b; } const g = A.createGain(); g.gain.value = 0; n.connect( g ); g.connect( out ); s.start( 0, Math.random() * 5 ); return g; };
		const wobble = ( g, freq, depth ) => { const o = A.createOscillator(), d = A.createGain(), t = A.createGain(); o.frequency.value = freq; d.gain.value = depth; t.gain.value = 1; g.disconnect(); g.connect( t ); t.connect( out ); o.connect( d ); d.connect( t.gain ); o.start(); };
		this.g = { traffic: chain( brown, .8, [ 'lowpass', 240, .4 ] ), hiss: chain( white, 1, [ 'bandpass', 900, .5 ] ), lap: chain( brown, 1.4, [ 'bandpass', 420, .7 ] ), slap: chain( white, .7, [ 'bandpass', 1500, .8 ] ), insects: chain( white, 1, [ 'bandpass', 5200, 26 ], [ 'bandpass', 5250, 18 ] ), insects2: chain( white, 1, [ 'bandpass', 3900, 30 ], [ 'bandpass', 3920, 20 ] ), spray: chain( white, .9, [ 'highpass', 500, .3 ], [ 'lowpass', 3800, .3 ] ) };
		wobble( this.g.lap, .23, .7 ); wobble( this.g.slap, .37, .9 ); wobble( this.g.insects, 17, .8 ); wobble( this.g.insects2, 9.5, .85 ); this.white = white; if ( this.city.life ) this.city.life.onDrip = ( x, y ) => this.drip( x, y );
	}
	drip( x, y ) {
		if ( ! this.on || Math.random() > .16 ) return; const A = this.ctx, d = Math.hypot( x - this.x, y - this.y ); if ( d > 14 ) return; const o = A.createOscillator(), g = A.createGain(), p = A.createStereoPanner(), t = A.currentTime, f = 900 + Math.random() * 1500; o.frequency.setValueAtTime( f, t ); o.frequency.exponentialRampToValueAtTime( f * 1.7, t + .05 ); g.gain.setValueAtTime( 0, t ); g.gain.linearRampToValueAtTime( .035 / ( 1 + d * .7 ), t + .003 ); g.gain.exponentialRampToValueAtTime( 1e-5, t + .09 );
		const side = ( x - this.x ) * Math.cos( this.yaw ) + ( y - this.y ) * Math.sin( this.yaw ); p.pan.value = Math.max( - .8, Math.min( .8, side / ( d + 1 ) ) ); o.connect( g ); g.connect( p ); p.connect( this.out ); o.start( t ); o.stop( t + .1 );
	}
	/** x east, y north, yaw in radians */
	update( x, y, yaw, dt ) {
		if ( ! this.on ) return; this.x = x; this.y = y; this.yaw = yaw; this.t = ( this.t || 0 ) - dt; if ( this.t > 0 ) return; this.t = .3; const now = this.ctx.currentTime, set = ( k, v ) => this.g[ k ].gain.setTargetAtTime( v, now, .8 ), w = near( this.src.water, x, y, 16 ), i = near( this.src.insects, x, y, 13 ) * ( this.city.manifest.states[ this.city.state ].insects ?? 1 ), r = near( this.roads, x, y, 90 ), wet = this.city.shared.wet.value;
		set( 'traffic', .16 + r * .5 ); set( 'hiss', r * ( .012 + wet * .03 ) ); set( 'lap', w * .55 ); set( 'slap', w * .035 ); set( 'insects', i * .5 ); set( 'insects2', i * .3 ); set( 'spray', near( this.city.jets.map( j => [ j[ 0 ] + j[ 3 ] * j[ 6 ], j[ 1 ] + j[ 4 ] * j[ 6 ] ] ), x, y, 11 ) * .13 );      // where the Merlion's water lands
	}
	mute( yes ) { if ( this.on ) this.out.gain.setTargetAtTime( yes ? 0 : .5, this.ctx.currentTime, .3 ); }
}
