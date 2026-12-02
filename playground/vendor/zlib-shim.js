// Browser stand-in for node:zlib, used only by just-bash's gzip/gunzip commands.
import { gzipSync as gz, gunzipSync as gunz } from "fflate";
const bytes = (b) => (b instanceof Uint8Array ? b : new TextEncoder().encode(String(b)));
export const gzipSync = (b, o = {}) => gz(bytes(b), { level: o.level ?? 6 });
export const gunzipSync = (b) => gunz(bytes(b));
export const constants = { Z_NO_COMPRESSION: 0, Z_BEST_SPEED: 1, Z_BEST_COMPRESSION: 9, Z_DEFAULT_COMPRESSION: -1 };
export default { gzipSync, gunzipSync, constants };
