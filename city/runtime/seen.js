// Which areas can be seen from where (city/build/visible.json, made by tools/py/visible.py). Areas behind buildings are not drawn.
// Away from the walkways, above eye height, or where something was rebuilt since the table was made, nothing is hidden.
export class Seen {
	constructor( table, chunks ) {
		this.table = table; this.key = null; this.now = null; if ( ! table ) return;
		this.order = new Map( table.order.map( ( id, i ) => [ id, i ] ) ); this.changed = new Set( table.order.filter( id => ! chunks.has( id ) || chunks.get( id ).info.shape !== table.areas[ id ] ).map( id => this.order.get( id ) ) );
	}
	static async open( base, chunks ) { try { const r = await fetch( base + 'visible.json' ); return new Seen( r.ok ? await r.json() : null, chunks ); } catch { return new Seen( null, chunks ); } }
	/** call when the camera moved; returns true when the answer changed */
	from( p ) {
		if ( ! this.table ) return false; const c = this.table.cell, key = `${Math.floor( p.x / c )},${Math.floor( - p.z / c )}`, e = this.table.places[ key ], here = e && p.y > e[ 1 ] - .9 && p.y < e[ 2 ] + .9 ? key : null; if ( here === this.key ) return false;
		this.key = here; if ( ! here ) { this.now = null; return true; }
		const bits = Uint8Array.from( atob( e[ 0 ] ), ch => ch.charCodeAt( 0 ) ), has = i => bits[ i >> 3 ] >> ( i & 7 ) & 1; this.now = has; for ( const i of this.changed ) if ( has( i ) ) { this.now = null; break; } return true;
	}
	has( id ) { if ( ! this.now ) return true; const i = this.order.get( id ); return i === undefined || this.changed.has( i ) || !! this.now( i ); }
}
