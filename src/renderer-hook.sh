# BEGIN end4 live palette capture
# Only capture desktop wallpapers. Leave previews and explicit screenshots alone.
desktop_capture=
explicit_capture=
for arg do
    case "$arg" in
        --screen-root|--screen-span) desktop_capture=1 ;;
        --screenshot|--screenshot-*) explicit_capture=1 ;;
    esac
done
if [ -n "$desktop_capture" ] && [ -z "$explicit_capture" ]; then
    palette_cache="${XDG_CACHE_HOME:-$HOME/.cache}/end4-live-wallpaper"
    if mkdir -p "$palette_cache"; then
        # Render at the output's native pixel size unless explicitly overridden.
        has_scaling= has_resolution= has_render_scale=
        for arg do
            case "$arg" in
                --scaling|--scaling=*) has_scaling=1 ;;
                --resolution|--resolution=*) has_resolution=1 ;;
                --render-scale|--render-scale=*) has_render_scale=1 ;;
            esac
        done
        [ -n "$has_scaling" ] || set -- "$@" --scaling fill
        [ -n "$has_resolution" ] || set -- "$@" --resolution full
        [ -n "$has_render_scale" ] || set -- "$@" --render-scale 1
        set -- "$@" --screenshot "$palette_cache/frame-$$.bmp" --screenshot-repeat --screenshot-delay 600
    fi
fi
# END end4 live palette capture

