import cytoscape from "cytoscape";

const layout = {
  name: "breadthfirst", directed: true, padding: 30, nodeDimensionsIncludeLabels: true,
};

export default {
  template: '<div style="height: 65vh"></div>',
  props: { elements: Array, stylesheet: Array },
  mounted() {
    this.cy = cytoscape({
      container: this.$el,
      elements: this.elements,
      style: this.stylesheet,
      layout,
    });
    this.cy.on("tap", "edge", event => this.$emit("edge_click", event.target.id()));
    this.observer = new ResizeObserver(() => {
      this.cy.resize();
      this.cy.fit(undefined, 30);
    });
    this.observer.observe(this.$el);
  },
  beforeUnmount() {
    this.observer.disconnect();
    this.cy.destroy();
  },
  watch: {
    elements(value) {
      this.cy.json({ elements: value });
      this.cy.layout(layout).run();
    },
    stylesheet(value) {
      this.cy.style(value);
    },
  },
};
