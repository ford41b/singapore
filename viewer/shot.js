// Used by tools/look.mjs: renders a view until it has settled, then says so. Not part of the normal viewer.
// The picture goes to an off-screen target and is read back, because software WebGPU has no window surface to draw to.
export async function run( { renderer, camera, city, look, walker, THREE }, q ) {
	const W = innerWidth, H = innerHeight, target = new THREE.RenderTarget( W, H, { type: THREE.UnsignedByteType, depthBuffer: false } );
	const frames = +( q.get( 'frames' ) || 24 ), scale = +( q.get( 'scale' ) || 1 ); look.setScale( scale ); look.grain.value = q.has( 'grain' ) ? .5 : .25;
	if ( q.has( 'eye' ) ) { const e = q.get( 'eye' ).split( ',' ).map( Number ), t = q.get( 'look' ).split( ',' ).map( Number ); camera.position.set( e[ 0 ], e[ 2 ], - e[ 1 ] ); camera.lookAt( t[ 0 ], t[ 2 ], - t[ 1 ] ); }
	if ( q.has( 'fov' ) ) { camera.fov = +q.get( 'fov' ); camera.updateProjectionMatrix(); }
	await city.stream( camera.position ); if ( q.has( 'raw' ) ) window.raw = true; const t0 = performance.now();
	for ( let i = 0; i < frames; i ++ ) { renderer.setRenderTarget( target ); look.render( 1 / 60 ); renderer.setRenderTarget( null ); if ( i % 12 === 11 && ! look.metering ) await look.measure(); await renderer.backend.device.queue.onSubmittedWorkDone(); await new Promise( r => requestAnimationFrame( r ) ); console.log( `frame ${i} ${( ( performance.now() - t0 ) / 1000 ).toFixed( 1 )}s` ); if ( look.wantAdapt !== undefined && i < 3 ) look.adapt = look.wantAdapt * city.auto; }
	const px = await renderer.readRenderTargetPixelsAsync( target, 0, 0, W, H ), c = document.createElement( 'canvas' ); c.width = W; c.height = H; const g = c.getContext( '2d' ), im = g.createImageData( W, H ), stride = px.length / H;
	for ( let y = 0; y < H; y ++ ) for ( let x = 0; x < W; x ++ ) { const i = y * stride + x * 4, o = ( y * W + x ) * 4; im.data[ o ] = px[ i ]; im.data[ o + 1 ] = px[ i + 1 ]; im.data[ o + 2 ] = px[ i + 2 ]; im.data[ o + 3 ] = 255; }
	g.putImageData( im, 0, 0 ); window.picture = c.toDataURL( 'image/png' ); document.title = 'ready';
}
