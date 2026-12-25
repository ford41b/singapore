// Used by tools/look.mjs: renders a view until it has settled, then says so. Not part of the normal viewer.
// The picture goes to an off-screen target and is read back, because software WebGPU has no window surface to draw to.
export async function run( { renderer, camera, city, look, THREE }, q ) {
	const W = innerWidth, H = innerHeight, target = new THREE.RenderTarget( W, H, { type: THREE.UnsignedByteType, depthBuffer: false } ), points = window.viewpoints || city.manifest.viewpoints || [];
	const frames = +( q.get( 'frames' ) || 24 ), xyz = s => s.split( ',' ).map( Number ), place = ( e, t ) => { camera.position.set( e[ 0 ], e[ 2 ], - e[ 1 ] ); camera.lookAt( t[ 0 ], t[ 2 ], - t[ 1 ] ); }, lens = f => { camera.fov = f; camera.updateProjectionMatrix(); };
	look.setScale( +( q.get( 'scale' ) || 1 ) ); look.grain.value = q.has( 'grain' ) ? .5 : .25; if ( q.has( 'raw' ) ) window.raw = true; window.pictures = {};
	// several views in one go: --at all, or --at boat-quay-street,merlion
	const at = q.get( 'at' ), many = at === 'all' ? points : at?.includes( ',' ) ? at.split( ',' ).filter( Boolean ).map( find ) : null;
	if ( many ) { for ( const v of many ) { place( v.eye, v.look ); lens( v.fov || 62 ); await shoot( v.id ); console.log( 'picture ' + v.id ); } document.title = 'ready'; return; }
	if ( at && ( points.some( p => p.id === at ) || ! city.places.some( p => p.id === at ) ) ) { const v = find( at ); place( v.eye, v.look ); lens( v.fov || 62 ); }
	if ( q.has( 'eye' ) ) place( xyz( q.get( 'eye' ) ), xyz( q.get( 'look' ) ) );
	if ( q.has( 'object' ) ) await frame( q.get( 'object' ) );
	if ( q.has( 'fov' ) ) lens( +q.get( 'fov' ) );
	await shoot( 'view' ); window.picture = window.pictures.view; document.title = 'ready';

	function find( id ) { const v = points.find( p => p.id === id ); if ( ! v ) throw new Error( `There is no place or viewpoint "${id}". Known: ${[ ...points, ...city.places ].map( p => p.id ).join( ', ' )}` ); return v; }
	async function shoot( name ) {
		await city.stream( camera.position ); const t0 = performance.now();
		for ( let i = 0; i < frames; i ++ ) {
			renderer.setRenderTarget( target ); look.render( 1 / 60 ); renderer.setRenderTarget( null ); if ( ( i === 2 || i === 5 ) && ! look.metering ) { await look.measure(); if ( look.wantAdapt !== undefined ) look.adapt = look.wantAdapt * city.auto; }          // the exposure of this view, not of the one before
			await renderer.backend.device.queue.onSubmittedWorkDone(); await new Promise( r => requestAnimationFrame( r ) ); console.log( `frame ${i} ${( ( performance.now() - t0 ) / 1000 ).toFixed( 1 )}s` );
		}
		const px = await renderer.readRenderTargetPixelsAsync( target, 0, 0, W, H ), c = document.createElement( 'canvas' ); c.width = W; c.height = H; const g = c.getContext( '2d' ), im = g.createImageData( W, H ), stride = px.length / H;
		for ( let y = 0; y < H; y ++ ) for ( let x = 0; x < W; x ++ ) { const i = y * stride + x * 4, o = ( y * W + x ) * 4; im.data[ o ] = px[ i ]; im.data[ o + 1 ] = px[ i + 1 ]; im.data[ o + 2 ] = px[ i + 2 ]; im.data[ o + 3 ] = 255; }
		g.putImageData( im, 0, 0 ); window.pictures[ name ] = c.toDataURL( 'image/png' );
	}
	/** step back from one object until it fills the picture */
	async function frame( id ) {
		const home = ( await ( await fetch( city.base + 'objects.json' ) ).json() )[ id ], box = new THREE.Box3(); if ( ! home ) throw new Error( `There is no object "${id}" in the built city. Look it up with: npm run world:find` );
		await city.stream( new THREE.Vector3( ( home[ 1 ][ 0 ] + home[ 2 ][ 0 ] ) / 2, 2, - ( home[ 1 ][ 1 ] + home[ 2 ][ 1 ] ) / 2 ) );
		for ( const c of city.chunks.values() ) if ( c.header?.ids.includes( id ) ) {
			const k = c.header.ids.indexOf( id ), R = c.header.ranges, p = c.geometry.attributes.position.array, ix = c.geometry.index.array, o = c.header.origin;
			R.forEach( ( r, i ) => { if ( r[ 1 ] === k ) { const b = city.rangeBox( p, ix, r[ 0 ], i + 1 < R.length ? R[ i + 1 ][ 0 ] : ix.length / 3 ); box.union( c.curve ? b.applyMatrix4( c.turn ) : b.translate( new THREE.Vector3( o[ 0 ], o[ 2 ], - o[ 1 ] ) ) ); } } );          // boats: where they are now
		}
		if ( box.isEmpty() ) throw new Error( `There is no object "${id}" in the built city. Look it up with: npm run world:find` );
		const c = box.getCenter( new THREE.Vector3() ); camera.position.copy( city.nearestOpen( c, box.getSize( new THREE.Vector3() ).length() ) ); camera.lookAt( c );
	}
}
