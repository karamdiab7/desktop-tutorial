/* @ds-bundle: {"format":3,"namespace":"CupertinoDesignSystem_c50699","components":[{"name":"Button","sourcePath":"components/buttons/Button.jsx"},{"name":"MediaControl","sourcePath":"components/buttons/MediaControl.jsx"},{"name":"PillLink","sourcePath":"components/buttons/PillLink.jsx"},{"name":"TextLink","sourcePath":"components/buttons/PillLink.jsx"},{"name":"SearchInput","sourcePath":"components/forms/SearchInput.jsx"},{"name":"ProductHero","sourcePath":"components/marketing/ProductHero.jsx"},{"name":"ProductTile","sourcePath":"components/marketing/ProductTile.jsx"},{"name":"GlassNav","sourcePath":"components/navigation/GlassNav.jsx"},{"name":"Card","sourcePath":"components/surfaces/Card.jsx"}],"sourceHashes":{"components/buttons/Button.jsx":"15f8d9446b6e","components/buttons/MediaControl.jsx":"27a446f03770","components/buttons/PillLink.jsx":"8fd662b72999","components/forms/SearchInput.jsx":"3661f24988e8","components/marketing/ProductHero.jsx":"8f790649ee56","components/marketing/ProductTile.jsx":"b77b24756e38","components/navigation/GlassNav.jsx":"80ccf0fa964f","components/surfaces/Card.jsx":"b8e1f00212a9"},"inlinedExternals":[],"unexposedExports":[]} */

(() => {

const __ds_ns = (window.CupertinoDesignSystem_c50699 = window.CupertinoDesignSystem_c50699 || {});

const __ds_scope = {};

(__ds_ns.__errors = __ds_ns.__errors || []);

// components/buttons/Button.jsx
try { (() => {
/** Primary CTA button. variant: "blue" (Apple Blue) | "dark" (near-black). */
function Button({
  variant = "blue",
  size = "md",
  disabled = false,
  children,
  onClick,
  style
}) {
  const [hover, setHover] = React.useState(false);
  const bg = variant === "dark" ? hover ? "#2d2d2f" : "#1d1d1f" : hover ? "#0077ed" : "#0071e3";
  return /*#__PURE__*/React.createElement("button", {
    onClick: onClick,
    disabled: disabled,
    onMouseEnter: () => setHover(true),
    onMouseLeave: () => setHover(false),
    style: {
      background: bg,
      color: "#ffffff",
      border: "1px solid transparent",
      borderRadius: "var(--radius-standard, 8px)",
      padding: size === "lg" ? "12px 22px" : "8px 15px",
      fontFamily: "var(--font-text)",
      fontSize: size === "lg" ? "var(--text-button-lg, 18px)" : "17px",
      fontWeight: size === "lg" ? 300 : 400,
      lineHeight: 1.17,
      letterSpacing: "-0.374px",
      cursor: disabled ? "default" : "pointer",
      opacity: disabled ? 0.42 : 1,
      outlineOffset: "3px",
      ...style
    },
    onFocus: e => e.currentTarget.style.outline = "2px solid #0071e3",
    onBlur: e => e.currentTarget.style.outline = "none"
  }, children);
}
Object.assign(__ds_scope, { Button });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/buttons/Button.jsx", error: String((e && e.message) || e) }); }

// components/buttons/MediaControl.jsx
try { (() => {
/** Circular media control (play/pause, carousel arrow). 44px min, presses to scale(0.9). */
function MediaControl({
  label = "›",
  size = 44,
  onClick,
  ariaLabel = "Media control",
  style
}) {
  const [pressed, setPressed] = React.useState(false);
  const [focus, setFocus] = React.useState(false);
  return /*#__PURE__*/React.createElement("button", {
    "aria-label": ariaLabel,
    onClick: onClick,
    onMouseDown: () => setPressed(true),
    onMouseUp: () => setPressed(false),
    onMouseLeave: () => setPressed(false),
    onFocus: () => setFocus(true),
    onBlur: () => setFocus(false),
    style: {
      width: size,
      height: size,
      borderRadius: "50%",
      border: "none",
      background: focus ? "#ffffff" : "rgba(210, 210, 215, 0.64)",
      color: focus ? "#000000" : "rgba(0, 0, 0, 0.48)",
      fontFamily: "var(--font-text)",
      fontSize: size * 0.45,
      lineHeight: 1,
      display: "inline-flex",
      alignItems: "center",
      justifyContent: "center",
      cursor: "pointer",
      transform: pressed ? "scale(0.9)" : "scale(1)",
      transition: "transform 120ms ease, background 120ms ease",
      outline: focus ? "2px solid #0071e3" : "none",
      outlineOffset: "2px",
      ...style
    }
  }, label);
}
Object.assign(__ds_scope, { MediaControl });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/buttons/MediaControl.jsx", error: String((e && e.message) || e) }); }

// components/buttons/PillLink.jsx
try { (() => {
/** Signature outline pill link — "Learn more ›" / "Shop". 980px radius. */
function PillLink({
  onDark = false,
  filled = false,
  href = "#",
  children,
  style,
  onClick
}) {
  const [hover, setHover] = React.useState(false);
  const color = onDark ? "#2997ff" : "#0066cc";
  return /*#__PURE__*/React.createElement("a", {
    href: href,
    onClick: onClick,
    onMouseEnter: () => setHover(true),
    onMouseLeave: () => setHover(false),
    style: {
      display: "inline-block",
      background: filled ? color : "transparent",
      color: filled ? onDark ? "#000" : "#fff" : color,
      border: `1px solid ${color}`,
      borderRadius: "var(--radius-pill, 980px)",
      padding: "8px 20px",
      fontFamily: "var(--font-text)",
      fontSize: "17px",
      letterSpacing: "-0.374px",
      textDecoration: hover && !filled ? "underline" : "none",
      ...style
    }
  }, children);
}

/** Bare text link with chevron — inline "Learn more ›". */
function TextLink({
  onDark = false,
  href = "#",
  chevron = true,
  children,
  style
}) {
  const [hover, setHover] = React.useState(false);
  return /*#__PURE__*/React.createElement("a", {
    href: href,
    onMouseEnter: () => setHover(true),
    onMouseLeave: () => setHover(false),
    style: {
      color: onDark ? "#2997ff" : "#0066cc",
      fontFamily: "var(--font-text)",
      fontSize: "14px",
      lineHeight: 1.43,
      letterSpacing: "-0.224px",
      textDecoration: hover ? "underline" : "none",
      ...style
    }
  }, children, chevron ? " ›" : "");
}
Object.assign(__ds_scope, { PillLink, TextLink });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/buttons/PillLink.jsx", error: String((e && e.message) || e) }); }

// components/forms/SearchInput.jsx
try { (() => {
/** Search / filter input on #fafafc with 3px hairline border, 11px radius. */
function SearchInput({
  placeholder = "Search",
  value,
  onChange,
  style
}) {
  const [focus, setFocus] = React.useState(false);
  return /*#__PURE__*/React.createElement("div", {
    style: {
      display: "inline-flex",
      alignItems: "center",
      gap: "8px",
      background: "#fafafc",
      border: "3px solid rgba(0, 0, 0, 0.04)",
      borderRadius: "var(--radius-comfortable, 11px)",
      padding: "0 14px",
      height: "44px",
      outline: focus ? "2px solid #0071e3" : "none",
      outlineOffset: "1px",
      ...style
    }
  }, /*#__PURE__*/React.createElement("span", {
    "aria-hidden": "true",
    style: {
      color: "rgba(0,0,0,0.48)",
      fontSize: "15px"
    }
  }, "\u2315"), /*#__PURE__*/React.createElement("input", {
    type: "text",
    placeholder: placeholder,
    value: value,
    onChange: onChange,
    onFocus: () => setFocus(true),
    onBlur: () => setFocus(false),
    style: {
      border: "none",
      outline: "none",
      background: "transparent",
      fontFamily: "var(--font-text)",
      fontSize: "17px",
      letterSpacing: "-0.374px",
      color: "rgba(0, 0, 0, 0.8)",
      width: "200px"
    }
  }));
}
Object.assign(__ds_scope, { SearchInput });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/forms/SearchInput.jsx", error: String((e && e.message) || e) }); }

// components/marketing/ProductHero.jsx
try { (() => {
/** Full-bleed product hero scene — black or light gray, centered headline + CTA pair. */
function ProductHero({
  dark = true,
  title = "Product name",
  subtitle = "",
  image,
  minHeight = "70vh",
  onBuy,
  onLearnMore,
  children
}) {
  return /*#__PURE__*/React.createElement("section", {
    style: {
      background: dark ? "#000000" : "#f5f5f7",
      color: dark ? "#ffffff" : "#1d1d1f",
      minHeight,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      textAlign: "center",
      padding: "72px 24px",
      gap: "8px"
    }
  }, /*#__PURE__*/React.createElement("h1", {
    style: {
      margin: 0,
      fontFamily: "var(--font-display)",
      fontSize: "clamp(40px, 5vw, 56px)",
      fontWeight: 600,
      lineHeight: 1.07,
      letterSpacing: "-0.28px"
    }
  }, title), subtitle ? /*#__PURE__*/React.createElement("p", {
    style: {
      margin: 0,
      fontFamily: "var(--font-display)",
      fontSize: "21px",
      fontWeight: 400,
      lineHeight: 1.19,
      letterSpacing: "0.231px",
      color: dark ? "rgba(255,255,255,0.75)" : "rgba(0,0,0,0.8)"
    }
  }, subtitle) : null, /*#__PURE__*/React.createElement("div", {
    style: {
      display: "flex",
      gap: "14px",
      marginTop: "16px",
      alignItems: "center"
    }
  }, /*#__PURE__*/React.createElement(__ds_scope.PillLink, {
    onDark: dark,
    onClick: onLearnMore
  }, "Learn more"), /*#__PURE__*/React.createElement(__ds_scope.Button, {
    onClick: onBuy
  }, "Buy")), image ? /*#__PURE__*/React.createElement("img", {
    src: image,
    alt: title,
    style: {
      marginTop: "40px",
      maxWidth: "min(680px, 90%)"
    }
  }) : children ? /*#__PURE__*/React.createElement("div", {
    style: {
      marginTop: "40px"
    }
  }, children) : null);
}
Object.assign(__ds_scope, { ProductHero });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/marketing/ProductHero.jsx", error: String((e && e.message) || e) }); }

// components/marketing/ProductTile.jsx
try { (() => {
/** Grid tile: image area on solid field, tile heading, caption, Learn more / Shop link pair. */
function ProductTile({
  dark = false,
  title = "Product",
  caption = "",
  image,
  imageHeight = 180,
  onLearnMore,
  onShop,
  style
}) {
  return /*#__PURE__*/React.createElement("div", {
    style: {
      background: dark ? "var(--surface-card-dark, #272729)" : "#ffffff",
      color: dark ? "#ffffff" : "#1d1d1f",
      borderRadius: "var(--radius-standard, 8px)",
      overflow: "hidden",
      fontFamily: "var(--font-text)",
      display: "flex",
      flexDirection: "column",
      ...style
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      height: imageHeight,
      background: dark ? "#1a1a1c" : "#f5f5f7",
      display: "flex",
      alignItems: "center",
      justifyContent: "center"
    }
  }, image ? /*#__PURE__*/React.createElement("img", {
    src: image,
    alt: title,
    style: {
      maxHeight: "85%",
      maxWidth: "85%"
    }
  }) : /*#__PURE__*/React.createElement("span", {
    style: {
      fontSize: "12px",
      color: dark ? "rgba(255,255,255,0.4)" : "rgba(0,0,0,0.35)",
      letterSpacing: "-0.12px"
    }
  }, "Product image")), /*#__PURE__*/React.createElement("div", {
    style: {
      padding: "20px 24px 24px",
      textAlign: "center"
    }
  }, /*#__PURE__*/React.createElement("h3", {
    style: {
      margin: 0,
      fontFamily: "var(--font-display)",
      fontSize: "28px",
      fontWeight: 400,
      lineHeight: 1.14,
      letterSpacing: "0.196px"
    }
  }, title), caption ? /*#__PURE__*/React.createElement("p", {
    style: {
      margin: "6px 0 0",
      fontSize: "14px",
      lineHeight: 1.29,
      letterSpacing: "-0.224px",
      color: dark ? "rgba(255,255,255,0.7)" : "rgba(0,0,0,0.8)"
    }
  }, caption) : null, /*#__PURE__*/React.createElement("div", {
    style: {
      display: "flex",
      justifyContent: "center",
      gap: "20px",
      marginTop: "12px"
    }
  }, /*#__PURE__*/React.createElement(__ds_scope.TextLink, {
    onDark: dark,
    href: "#",
    style: {
      cursor: "pointer"
    }
  }, "Learn more"), /*#__PURE__*/React.createElement(__ds_scope.TextLink, {
    onDark: dark,
    href: "#",
    style: {
      cursor: "pointer"
    }
  }, "Shop"))));
}
Object.assign(__ds_scope, { ProductTile });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/marketing/ProductTile.jsx", error: String((e && e.message) || e) }); }

// components/navigation/GlassNav.jsx
try { (() => {
/** Sticky translucent glass navigation — rgba(0,0,0,.8) + saturate(180%) blur(20px), 48px tall. */
function GlassNav({
  brand = "Brand",
  links = ["Store", "Products", "Support"],
  onNavigate,
  sticky = true,
  style
}) {
  const [hovered, setHovered] = React.useState(null);
  const linkStyle = active => ({
    color: "#ffffff",
    opacity: active ? 1 : 0.8,
    fontFamily: "var(--font-text)",
    fontSize: "12px",
    fontWeight: 400,
    letterSpacing: "-0.12px",
    textDecoration: active ? "underline" : "none",
    cursor: "pointer"
  });
  return /*#__PURE__*/React.createElement("nav", {
    style: {
      position: sticky ? "sticky" : "relative",
      top: 0,
      zIndex: 100,
      height: "var(--nav-height, 48px)",
      background: "var(--nav-glass-bg, rgba(0,0,0,0.8))",
      backdropFilter: "saturate(180%) blur(20px)",
      WebkitBackdropFilter: "saturate(180%) blur(20px)",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      gap: "36px",
      padding: "0 24px",
      ...style
    }
  }, /*#__PURE__*/React.createElement("span", {
    style: {
      color: "#ffffff",
      fontFamily: "var(--font-display)",
      fontSize: "14px",
      fontWeight: 600,
      letterSpacing: "-0.224px",
      cursor: "pointer"
    },
    onClick: () => onNavigate && onNavigate("home")
  }, brand), links.map(l => /*#__PURE__*/React.createElement("a", {
    key: l,
    onMouseEnter: () => setHovered(l),
    onMouseLeave: () => setHovered(null),
    onClick: () => onNavigate && onNavigate(l),
    style: linkStyle(hovered === l)
  }, l)), /*#__PURE__*/React.createElement("span", {
    "aria-label": "Search",
    style: {
      color: "#fff",
      opacity: 0.8,
      fontSize: "14px",
      cursor: "pointer"
    }
  }, "\u2315"));
}
Object.assign(__ds_scope, { GlassNav });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/navigation/GlassNav.jsx", error: String((e && e.message) || e) }); }

// components/surfaces/Card.jsx
try { (() => {
/** Surface card. Light (#f5f5f7 or white+shadow) or dark (#272729) — no borders. */
function Card({
  dark = false,
  elevated = false,
  radius = 8,
  padding = "24px",
  children,
  style
}) {
  return /*#__PURE__*/React.createElement("div", {
    style: {
      background: dark ? "var(--surface-card-dark, #272729)" : elevated ? "#ffffff" : "var(--surface-card-light, #f5f5f7)",
      color: dark ? "#ffffff" : "var(--near-black, #1d1d1f)",
      borderRadius: radius,
      boxShadow: elevated ? "var(--shadow-card, rgba(0,0,0,0.22) 3px 5px 30px 0px)" : "none",
      padding,
      fontFamily: "var(--font-text)",
      ...style
    }
  }, children);
}
Object.assign(__ds_scope, { Card });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/surfaces/Card.jsx", error: String((e && e.message) || e) }); }

__ds_ns.Button = __ds_scope.Button;

__ds_ns.MediaControl = __ds_scope.MediaControl;

__ds_ns.PillLink = __ds_scope.PillLink;

__ds_ns.TextLink = __ds_scope.TextLink;

__ds_ns.SearchInput = __ds_scope.SearchInput;

__ds_ns.ProductHero = __ds_scope.ProductHero;

__ds_ns.ProductTile = __ds_scope.ProductTile;

__ds_ns.GlassNav = __ds_scope.GlassNav;

__ds_ns.Card = __ds_scope.Card;

})();
