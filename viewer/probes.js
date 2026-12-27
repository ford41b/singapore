// Used by tools/probes.mjs: photographs the surroundings from many points, with the real materials, for reflections.
export async function run( { renderer, scene, camera, city, look, THREE }, q ) {
	const list = JSON.parse( await window.probeList() ), N = 128, rt = new THREE.RenderTarget( N, N, { type: THREE.HalfFloatType } ), cam = new THREE.PerspectiveCamera( 90, 1, .05, 4000 ), S = city.shared, dirs = [ [ 1, 0, 0 ], [ - 1, 0, 0 ], [ 0, 1, 0 ], [ 0, - 1, 0 ], [ 0, 0, 1 ], [ 0, 0, - 1 ] ], ups = [ [ 0, 1, 0 ], [ 0, 1, 0 ], [ 0, 0, 1 ], [ 0, 0, - 1 ], [ 0, 1, 0 ], [ 0, 1, 0 ] ];
	// surfaces stop at 90 after exposure, so a sunny state needs a darker one or its sky and sunlit walls are cut off
	const scale = Math.max( 8, city.manifest.states[ city.state ].probes.sky_light / 10 ); S.ssr.value = 0; S.exposure.value = 1 / scale; S.haze.value *= 1; renderer.setSize( N * 2, N * 2, false );
	for ( let i = 0; i < list.length; i ++ ) {
		const p = new THREE.Vector3( list[ i ].at[ 0 ], list[ i ].at[ 2 ], - list[ i ].at[ 1 ] ), out = new Uint16Array( 6 * N * N * 4 ); await city.stream( p );
		for ( let f = 0; f < 6; f ++ ) {
			cam.position.copy( p ); cam.up.set( ...ups[ f ] ); cam.lookAt( p.x + dirs[ f ][ 0 ], p.y + dirs[ f ][ 1 ], p.z + dirs[ f ][ 2 ] ); cam.updateMatrixWorld(); city.update( cam, 0 ); renderer.setRenderTarget( rt ); renderer.render( scene, cam ); renderer.setRenderTarget( null );
			const px = await renderer.readRenderTargetPixelsAsync( rt, 0, 0, N, N ), st = px.length / N; for ( let y = 0; y < N; y ++ ) out.set( px.subarray( y * st, y * st + N * 4 ), ( f * N + y ) * N * 4 );
		}
		let s = ''; const b = new Uint8Array( out.buffer ); for ( let k = 0; k < b.length; k += 32768 ) s += String.fromCharCode( ...b.subarray( k, k + 32768 ) ); await window.probeDone( i, btoa( s ), JSON.stringify( { box: list[ i ].box, scale } ) ); const m = renderer.info.memory; console.log( `frame ${i}0 graphics memory ${( m.total / 1048576 ).toFixed( 0 )} MB: shapes ${( ( m.attributesSize + m.indexAttributesSize ) / 1048576 ).toFixed( 0 )}, textures ${( m.texturesSize / 1048576 ).toFixed( 0 )}, areas ${[ ...city.chunks.values() ].filter( c => c.status === 'ready' ).length}` );
	}
	document.title = 'ready';
}
